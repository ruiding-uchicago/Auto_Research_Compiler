"""Phase 0 harvest — CALiSol-23 Li-electrolyte conductivity KG (id="calisol").

Source
------
CALiSol-23 (Conductivity Atlas for Li-salts and Solvents).
  Paper:   Thomsen, B.E. et al., Sci. Data 2024, DOI 10.1038/s41597-024-03575-8
  Dataset: DTU Data, DOI 10.11583/DTU.c.6929599.v1 (CC-BY-4.0)
  GitHub:  https://github.com/Pele0599/CALiSol-23  (MIT; mirrors DTU CSV)

The dataset contains 13,825 experimental ionic conductivity measurements
(mS/cm) for Li-salt / organic-solvent electrolyte formulations spanning:
  - 14 lithium salts  (LiPF6, LiBF4, LiFSI, LiTDI, LiPDI, LiTFSI,
                       LiClO4, LiAsF6, LiBOB, LiCF3SO3, LiBPFPB,
                       LiBMB, LiN(CF3SO2)2)
  - 38 organic solvents  (EC, PC, DMC, EMC, DEC, DME, DMSO, AN, …)
  - Temperature: 194–477 K
  - Concentration c: 0–4 mol/kg or mol/L (77 % mol/kg, 23 % mol/L)

KG schema
---------
Each CSV row is a unique (formulation, T, c, k) measurement, reified as a
Formulation node:

    (Formulation) -[has_salt]             -> (LithiumSalt)    always
    (Formulation) -[has_solvent]          -> (Solvent)         one triple per active solvent
    (Formulation) -[has_salt_fraction_bin]-> (Bin)             concentration quartile
    (Formulation) -[has_conductivity_bin] -> (Bin)             conductivity quartile
    (Formulation) -[at_temperature_bin]   -> (Bin)             temperature quartile

  523 rows with null conductivity skip the has_conductivity_bin triple.
  Negative concentrations (-0.005, one row) and negative conductivities
  (-0.17, one row) are measurement artefacts; negative k rows skip the
  has_conductivity_bin triple, negative c rows fall into Q1.

Binning
-------
Quartile (Q1/Q2/Q3/Q4) bins computed from the full dataset distribution:
  Conductivity (mS/cm): edges at Q25=1.02 / Q50=2.88 / Q75=6.04
  Temperature (K):      edges at Q25=253.35 / Q50=282.85 / Q75=312.45
  Concentration:        edges at Q25=0.47 / Q50=0.80 / Q75=1.06
  (Concentration has mixed units — mol/kg and mol/L rows are binned together
   because the two distributions overlap substantially; caveat noted.)

Provenance / year / doi
-----------------------
provenance = "calisol#<row>" (0-indexed row number in the CSV).
doi        = per-row source-paper DOI (all 13,825 rows non-null).
year       = absent from source; set to "" (no fabrication).

License
-------
CC-BY-4.0 — verified from the PMC article (PMC11237020) and DTU Data page:
"All the data are publicly available from DTU Data … as a single CSV file
under the CC BY 4.0 license."

Lineage
-------
primary_doi          : 10.11583/DTU.c.6929599.v1
upstream_dataset_ids : per-row source-paper DOIs (38 papers)
generation_process   : experimental
extraction_pipeline  : own parser (this script)
retrieved_at         : 2026-07-22

Run
---
    cd /path/to/2026_Jun_KGFM
    python -m data_pipeline.harvest_calisol
"""
from __future__ import annotations

import os
import re
import urllib.request

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed", "calisol")
RAW = os.path.join(DATA_ROOT, "raw", "calisol")
_CSV = os.path.join(RAW, "CALiSol-23_Dataset.csv")

# GitHub mirror of DTU Data DOI 10.11583/DTU.c.6929599.v1
_CSV_URL = (
    "https://raw.githubusercontent.com/Pele0599/CALiSol-23/main/"
    "CALiSol-23%20Dataset.csv"
)

SOURCE_DOMAIN = "calisol"
DATASET_DOI = "10.11583/DTU.c.6929599.v1"

COLS12 = [
    "head_id", "relation_id", "tail_id",
    "head_text", "relation_text", "tail_text",
    "head_type", "tail_type",
    "source_domain", "provenance", "year", "doi",
]

# ---------------------------------------------------------------------------
# Solvent metadata (column name → full name)
# ---------------------------------------------------------------------------
SOLVENT_COLS = [
    "EC", "PC", "DMC", "EMC", "DEC", "DME", "DMSO", "AN", "MOEMC", "TFP",
    "EA", "MA", "FEC", "DOL", "2-MeTHF", "DMM", "Freon 11",
    "Methylene chloride", "THF", "Toluene", "Sulfolane", "2-Glyme", "3-Glyme",
    "4-Glyme", "3-Me-2-Oxazolidinone", "3-MeSulfolane", "Ethyldiglyme", "DMF",
    "Ethylbenzene", "Ethylmonoglyme", "Benzene", "g-Butyrolactone", "Cumene",
    "Propylsulfone", "Pseudocumeme", "TEOS", "m-Xylene", "o-Xylene",
]

SOLVENT_FULLNAME: dict[str, str] = {
    "EC": "Ethylene carbonate",
    "PC": "Propylene carbonate",
    "DMC": "Dimethyl carbonate",
    "EMC": "Ethyl methyl carbonate",
    "DEC": "Diethyl carbonate",
    "DME": "Dimethoxyethane",
    "DMSO": "Dimethyl sulfoxide",
    "AN": "Acetonitrile",
    "MOEMC": "2-Methoxyethyl methyl carbonate",
    "TFP": "Tris(2,2,2-trifluoroethyl) phosphate",
    "EA": "Ethyl acetate",
    "MA": "Methyl acetate",
    "FEC": "Fluoroethylene carbonate",
    "DOL": "Dioxolane",
    "2-MeTHF": "2-Methyltetrahydrofuran",
    "DMM": "Dipropylene glycol dimethyl ether",
    "Freon 11": "Trichlorofluoromethane",
    "Methylene chloride": "Methylene chloride",
    "THF": "Tetrahydrofuran",
    "Toluene": "Toluene",
    "Sulfolane": "Sulfolane",
    "2-Glyme": "Diglyme",
    "3-Glyme": "Triglyme",
    "4-Glyme": "Tetraglyme",
    "3-Me-2-Oxazolidinone": "3-Me-2-Oxazolidinone",
    "3-MeSulfolane": "3-Methylsulfolane",
    "Ethyldiglyme": "2-(2-Ethoxyethoxy)ethanol",
    "DMF": "Dimethylformamide",
    "Ethylbenzene": "Ethylbenzene",
    "Ethylmonoglyme": "Ethylene glycol monomethyl ether",
    "Benzene": "Benzene",
    "g-Butyrolactone": "gamma-Butyrolactone",
    "Cumene": "Cumene",
    "Propylsulfone": "Propyl sulfone",
    "Pseudocumeme": "1,2,4-Trimethylbenzene",
    "TEOS": "Tetraethyl orthosilicate",
    "m-Xylene": "m-Xylene",
    "o-Xylene": "o-Xylene",
}

# ---------------------------------------------------------------------------
# Salt metadata
# ---------------------------------------------------------------------------
SALT_FULLNAME: dict[str, str] = {
    "LiPF6": "Lithium hexafluorophosphate",
    "LiBF4": "Lithium tetrafluoroborate",
    "LiFSI": "Lithium bis(fluorosulfonyl)imide",
    "LiTDI": "Lithium 2-trifluoromethyl-4,5-dicyanoimidazole",
    "LiPDI": "Lithium 4,5-dicyano-2-(pentafluoroethyl)imidazolide",
    "LiTFSI": "Lithium bis(trifluoromethanesulfonyl)imide",
    "LiClO4": "Lithium perchlorate",
    "LiAsF6": "Lithium hexafluoroarsenate",
    "LiBOB": "Lithium bis(oxalato)borate",
    "LiCF3SO3": "Lithium triflate",
    "LiBPFPB": "Lithium bis(perfluoropinacolato)borate",
    "LiBMB": "Lithium bis(malonato)borate",
    "LiN(CF3SO2)2": "Lithium bis(trifluoromethanesulfonimide)",
}

# ---------------------------------------------------------------------------
# ID helpers
# ---------------------------------------------------------------------------
def _norm(text: str) -> str:
    """Lowercase, strip, collapse internal whitespace to underscore."""
    return re.sub(r"\s+", "_", str(text).strip().lower())


def _solvent_id(col: str) -> str:
    """mol:<normalized_abbreviation>"""
    return f"mol:{_norm(col)}"


def _salt_id(name: str) -> str:
    """salt:<normalized_name>"""
    return f"salt:{_norm(name)}"


def _form_id(idx: int) -> str:
    """proc:calisol_<0-indexed-row>"""
    return f"proc:calisol_{idx}"


# ---------------------------------------------------------------------------
# Binning
# ---------------------------------------------------------------------------
def _make_quartile_bins(
    values: pd.Series,
    prop: str,
    unit_id: str,
    unit_text: str,
) -> tuple[list[str], list[str], list[float]]:
    """
    Compute quartile edges and return (bin_ids, bin_texts, edges).

    edges = [q25, q50, q75] — the three interior cut-points.
    Bin 0 (Q1): value < q25
    Bin 1 (Q2): q25 <= value < q50
    Bin 2 (Q3): q50 <= value < q75
    Bin 3 (Q4): value >= q75

    Bin IDs use rounded numeric values with '.' replaced by 'p'.
    Outer bins use 'lo' / 'hi' tokens for the open-ended side.
    """
    clean = values.dropna()
    q25, q50, q75 = clean.quantile([0.25, 0.50, 0.75]).tolist()

    def _f(v: float, decimals: int = 2) -> str:
        """Float → ID-safe string (e.g. 6.04 → '6p04')."""
        s = f"{v:.{decimals}f}".rstrip("0").rstrip(".")
        return s.replace(".", "p") if "." in s else s

    edges = [q25, q50, q75]
    lo_ids = ["lo", _f(q25), _f(q50), _f(q75)]
    hi_ids = [_f(q25), _f(q50), _f(q75), "hi"]

    bin_ids = [
        f"bin:{prop}_{lo_ids[i]}_{hi_ids[i]}_{unit_id}"
        for i in range(4)
    ]
    bin_texts = [
        f"< {q25:.2f} {unit_text}",
        f"{q25:.2f}-{q50:.2f} {unit_text}",
        f"{q50:.2f}-{q75:.2f} {unit_text}",
        f">= {q75:.2f} {unit_text}",
    ]
    return bin_ids, bin_texts, edges


def _classify(value: float, edges: list[float], bin_ids: list[str],
              bin_texts: list[str], skip_nonpositive: bool = False
              ) -> tuple[str | None, str | None]:
    """Return (bin_id, bin_text) for a scalar value, or (None, None)."""
    if pd.isna(value):
        return None, None
    if skip_nonpositive and value <= 0:
        return None, None
    i = int(np.searchsorted(edges, value, side="right"))
    i = min(i, 3)
    return bin_ids[i], bin_texts[i]


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
def _ensure_csv() -> None:
    os.makedirs(RAW, exist_ok=True)
    if os.path.exists(_CSV) and os.path.getsize(_CSV) > 100_000:
        print(f"[calisol] CSV already cached: {_CSV}")
        return
    print(f"[calisol] downloading {_CSV_URL}")
    urllib.request.urlretrieve(_CSV_URL, _CSV)
    print(f"[calisol] downloaded {os.path.getsize(_CSV):,} bytes -> {_CSV}")


# ---------------------------------------------------------------------------
# Main harvest
# ---------------------------------------------------------------------------
def harvest_calisol() -> None:
    _ensure_csv()

    df = pd.read_csv(_CSV)
    assert len(df) > 0, "empty CSV"
    print(f"[calisol] loaded {len(df):,} rows × {len(df.columns)} columns")

    # Normalize salt names: strip leading/trailing whitespace
    df["salt"] = df["salt"].str.strip()

    # ------------------------------------------------------------------
    # Build quartile bin tables for the three continuous properties
    # ------------------------------------------------------------------
    k_ids, k_texts, k_edges = _make_quartile_bins(
        df["k"], "conductivity", "ms_cm", "mS/cm")
    T_ids, T_texts, T_edges = _make_quartile_bins(
        df["T"], "temperature", "k", "K")
    c_ids, c_texts, c_edges = _make_quartile_bins(
        df["c"], "salt_conc", "mol", "mol")

    print(f"[calisol] conductivity Q edges (mS/cm): {[round(e,3) for e in k_edges]}")
    print(f"[calisol] temperature  Q edges (K):     {[round(e,3) for e in T_edges]}")
    print(f"[calisol] concentration Q edges (mol):  {[round(e,3) for e in c_edges]}")

    # ------------------------------------------------------------------
    # Emit triples
    # ------------------------------------------------------------------
    rows: list[dict] = []

    def emit(fid: str, f_text: str, rid: str, r_text: str,
             tid: str, t_text: str, t_type: str,
             prov: str, doi_str: str) -> None:
        rows.append({
            "head_id": fid,
            "relation_id": rid,
            "tail_id": tid,
            "head_text": f_text,
            "relation_text": r_text,
            "tail_text": t_text,
            "head_type": "Formulation",
            "tail_type": t_type,
            "source_domain": SOURCE_DOMAIN,
            "provenance": prov,
            "year": "",
            "doi": doi_str,
        })

    for idx, row in df.iterrows():
        salt = row["salt"]
        fid = _form_id(idx)
        f_text = f"calisol electrolyte {idx}"
        prov = f"calisol#{idx}"
        doi_str = str(row["doi"]) if pd.notna(row["doi"]) else ""

        # -- has_salt -------------------------------------------------------
        salt_text = SALT_FULLNAME.get(salt, salt)
        emit(fid, f_text, "has_salt", "has salt",
             _salt_id(salt), salt_text, "LithiumSalt", prov, doi_str)

        # -- has_solvent (one per active solvent) ---------------------------
        for scol in SOLVENT_COLS:
            frac = row.get(scol)
            if pd.isna(frac) or frac <= 0:
                continue
            sfull = SOLVENT_FULLNAME.get(scol, scol)
            emit(fid, f_text, "has_solvent", "has solvent",
                 _solvent_id(scol), sfull, "Solvent", prov, doi_str)

        # -- has_salt_fraction_bin (concentration quartile) ----------------
        c_val = float(row["c"]) if pd.notna(row["c"]) else float("nan")
        cbid, cbtext = _classify(c_val, c_edges, c_ids, c_texts)
        if cbid is not None:
            emit(fid, f_text, "has_salt_fraction_bin", "has salt fraction bin",
                 cbid, cbtext, "Bin", prov, doi_str)

        # -- has_conductivity_bin (skip null or non-positive k) ------------
        k_val = float(row["k"]) if pd.notna(row["k"]) else float("nan")
        kbid, kbtext = _classify(k_val, k_edges, k_ids, k_texts,
                                  skip_nonpositive=True)
        if kbid is not None:
            emit(fid, f_text, "has_conductivity_bin", "has conductivity bin",
                 kbid, kbtext, "Bin", prov, doi_str)

        # -- at_temperature_bin --------------------------------------------
        T_val = float(row["T"]) if pd.notna(row["T"]) else float("nan")
        tbid, tbtext = _classify(T_val, T_edges, T_ids, T_texts)
        if tbid is not None:
            emit(fid, f_text, "at_temperature_bin", "at temperature bin",
                 tbid, tbtext, "Bin", prov, doi_str)

    out = pd.DataFrame(rows, columns=COLS12)

    # Sanity: no fully-identical duplicate rows expected, but guard anyway
    dup_full = out.duplicated().sum()
    if dup_full > 0:
        print(f"[calisol] warning: dropping {dup_full} fully-identical rows")
        out = out.drop_duplicates().reset_index(drop=True)

    # ------------------------------------------------------------------
    # Write outputs
    # ------------------------------------------------------------------
    os.makedirs(PROC, exist_ok=True)

    out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)

    # entities.tsv
    heads = out[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = out[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = (pd.concat([heads, tails], ignore_index=True)
              .drop_duplicates(subset="id")
              .sort_values("id")
              .reset_index(drop=True))
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)

    # relations.tsv
    rels = (out[["relation_id", "relation_text"]]
              .drop_duplicates(subset="relation_id")
              .sort_values("relation_id")
              .reset_index(drop=True))
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # ------------------------------------------------------------------
    # Report
    # ------------------------------------------------------------------
    n_ents = len(ents)
    n_rels = len(rels)
    doi_cov = (out["doi"].str.len() > 0).sum()
    print(f"[calisol] DONE: triples={len(out):,}  entities={n_ents:,}  "
          f"relations={n_rels}")
    print(f"  by relation:")
    for rel, cnt in out["relation_id"].value_counts().items():
        print(f"    {rel}: {cnt:,}")
    print(f"  entity types: {ents['type'].value_counts().to_dict()}")
    print(f"  doi coverage: {doi_cov:,}/{len(out):,} "
          f"({100*doi_cov/len(out):.0f}%)")
    print(f"  conductivity bins: {k_ids}")
    print(f"  temperature bins:  {T_ids}")
    print(f"  concentration bins:{c_ids}")


if __name__ == "__main__":
    harvest_calisol()
