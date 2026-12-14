"""Phase 0 — high-entropy-alloys (hea) KG harvest.

Merges TWO public GitHub datasets into ONE `hea` knowledge graph:

  1. CitrineInformatics/MPEA_dataset  (MPEA_dataset.csv, 1545 records)
     Experimental multi-principal-element-alloy mechanical dataset with per-row
     DOI + year.  Yields relational + attribute edges:
       (alloy)-[has_phase]->(BCC/FCC/other)
       (alloy)-[has_hardness/has_yield_strength/has_ultimate_tensile_strength/
                has_elongation/has_density/has_young_modulus]->(binned Value class)
       (alloy)-[has_microstructure/has_processing_method]->(category)
       (alloy)-[contains_element]->(element)          # parsed from FORMULA

  2. Iman-Peivaste/ML_HEAs_Phase_Dataset (Dataset/dataset11252_79.csv, 11252 rows,
     deduplicated to unique alloys) Phase-classification dataset with computed
     thermodynamic descriptors.  Yields:
       (alloy)-[has_phase]->(BCC/FCC/HCP/IM/AM/...)
       (alloy)-[has_valence_electron_concentration/has_mixing_enthalpy/
                has_mixing_entropy/has_melting_point/has_electronegativity]->(class)
       (alloy)-[contains_element]->(element)          # nonzero composition columns
     No per-row DOI/year -> year="" doi="".

Elements are SHARED entities across both sources, cross-linking the two datasets
into one connected KG.

Raw downloads are cached under data/raw/hea/ and reused on retry.

Output (additive; only data/processed/hea/ + data/raw/hea/ are touched):
    data/processed/hea/triples.parquet   (12 cols, same schema as battery KG)
    data/processed/hea/entities.tsv      (id, text, type)
    data/processed/hea/relations.tsv     (relation_id, relation_text)

Run:
    python -m data_pipeline.harvest_hea
"""
from __future__ import annotations

import os
import re

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "hea")
PROC = os.path.join(DATA_ROOT, "processed", "hea")

_MPEA_URL = ("https://raw.githubusercontent.com/CitrineInformatics/"
             "MPEA_dataset/master/MPEA_dataset.csv")
_MPEA_CSV = os.path.join(RAW, "MPEA_dataset.csv")

_PEIV_URL = ("https://raw.githubusercontent.com/Iman-Peivaste/"
             "ML_HEAs_Phase_Dataset/main/Dataset/dataset11252_79.csv")
_PEIV_CSV = os.path.join(RAW, "dataset11252_79.csv")

_SOURCE = "hea"

# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
_ELEMENTS = {
    "H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne", "Na", "Mg", "Al",
    "Si", "P", "S", "Cl", "Ar", "K", "Ca", "Sc", "Ti", "V", "Cr", "Mn", "Fe",
    "Co", "Ni", "Cu", "Zn", "Ga", "Ge", "As", "Se", "Br", "Kr", "Rb", "Sr",
    "Y", "Zr", "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd", "In", "Sn",
    "Sb", "Te", "I", "Xe", "Cs", "Ba", "La", "Ce", "Pr", "Nd", "Pm", "Sm",
    "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu", "Hf", "Ta", "W",
    "Re", "Os", "Ir", "Pt", "Au", "Hg", "Tl", "Pb", "Bi",
}


def _norm(text: str) -> str:
    """Lowercase, collapse whitespace, keep alnum + . + - as id body."""
    t = str(text).strip().lower()
    t = re.sub(r"\s+", "", t)
    return t


def _download(url: str, path: str) -> None:
    """Fetch to `path` if not already cached; reuse on retry."""
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    import urllib.request
    urllib.request.urlretrieve(url, path)


def _parse_elements_formula(formula: str) -> list[str]:
    """Elements from an MPEA FORMULA like 'Al0.25 Co1 Fe1 Ni1'."""
    out: list[str] = []
    for tok in re.findall(r"[A-Z][a-z]?", str(formula)):
        if tok in _ELEMENTS and tok not in out:
            out.append(tok)
    return out


def _fnum(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if v != v:  # NaN
        return None
    return v


def _bin(value, edges: list[tuple[float, str]], default: str) -> str:
    """edges = [(upper_exclusive, label), ...] ascending; else default."""
    for hi, label in edges:
        if value < hi:
            return label
    return default


# binning schemes: attr -> (edges, default_label_for_top_bin)
_HARDNESS = ([(200, "low"), (400, "medium"), (600, "high")], "very-high")
_YIELD = ([(300, "low"), (800, "medium"), (1500, "high")], "very-high")
_UTS = ([(500, "low"), (1000, "medium"), (1800, "high")], "very-high")
_ELONG = ([(5, "very-low"), (15, "low"), (30, "medium")], "high")
_DENSITY = ([(6, "low"), (8, "medium"), (10, "high")], "very-high")
_MODULUS = ([(100, "low"), (200, "medium")], "high")
_VEC = ([(6.5, "low"), (7.5, "medium"), (8.5, "high")], "very-high")
_ENTHALPY = ([(-20, "very-negative"), (-10, "negative"), (0, "slightly-negative")],
             "positive")
_ENTROPY = ([(11, "low"), (13.5, "medium"), (15.5, "high")], "very-high")
_MELTING = ([(1200, "low"), (1600, "medium"), (2000, "high")], "very-high")
_EN = ([(1.5, "low"), (1.8, "medium")], "high")


# ---------------------------------------------------------------------------
# builders
# ---------------------------------------------------------------------------
def _row(head_id, rel_id, tail_id, head_text, rel_text, tail_text,
         head_type, tail_type, prov, year, doi) -> dict:
    return dict(
        head_id=head_id, relation_id=rel_id, tail_id=tail_id,
        head_text=head_text, relation_text=rel_text, tail_text=tail_text,
        head_type=head_type, tail_type=tail_type, source_domain=_SOURCE,
        provenance=prov, year=year, doi=doi,
    )


def _build_mpea() -> list[dict]:
    df = pd.read_csv(_MPEA_CSV)
    rows: list[dict] = []

    # column -> (relation_id, relation_text, tail_type, bin_scheme)
    attr_cols = {
        "PROPERTY: HV": ("has_hardness", "has hardness", "hardness_class", _HARDNESS),
        "PROPERTY: YS (MPa)": ("has_yield_strength", "has yield strength",
                               "strength_class", _YIELD),
        "PROPERTY: UTS (MPa)": ("has_ultimate_tensile_strength",
                                "has ultimate tensile strength", "strength_class", _UTS),
        "PROPERTY: Elongation (%)": ("has_elongation", "has elongation",
                                     "elongation_class", _ELONG),
        "PROPERTY: Exp. Density (g/cm$^3$)": ("has_density", "has density",
                                              "density_class", _DENSITY),
        "PROPERTY: Exp. Young modulus (GPa)": ("has_young_modulus",
                                               "has young modulus", "modulus_class",
                                               _MODULUS),
    }

    for i, r in df.iterrows():
        formula = str(r["FORMULA"]).strip()
        if not formula or formula.lower() == "nan":
            continue
        aid = "alloy:" + _norm(formula)
        prov = f"hea#mpea:{r.get('IDENTIFIER: Reference ID', '')}:{i}"
        doi = str(r.get("REFERENCE: doi", "") or "").strip()
        doi = "" if doi.lower() == "nan" else doi
        yr = _fnum(r.get("REFERENCE: year"))
        year = str(int(yr)) if yr is not None else ""

        # phase
        phase = str(r.get("PROPERTY: BCC/FCC/other", "") or "").strip()
        if phase and phase.lower() != "nan":
            rows.append(_row(aid, "has_phase", "phase:" + _norm(phase),
                             formula, "has phase", phase, "Alloy", "Phase",
                             prov, year, doi))

        # microstructure
        micro = str(r.get("PROPERTY: Microstructure", "") or "").strip()
        if micro and micro.lower() != "nan":
            rows.append(_row(aid, "has_microstructure",
                             "microstructure:" + _norm(micro), formula,
                             "has microstructure", micro, "Alloy",
                             "Microstructure", prov, year, doi))

        # processing method
        proc = str(r.get("PROPERTY: Processing method", "") or "").strip()
        if proc and proc.lower() != "nan":
            rows.append(_row(aid, "has_processing_method",
                             "process:" + _norm(proc), formula,
                             "has processing method", proc, "Alloy",
                             "ProcessMethod", prov, year, doi))

        # binned mechanical attributes
        for col, (rid, rtext, ttype, scheme) in attr_cols.items():
            v = _fnum(r.get(col))
            if v is None:
                continue
            label = _bin(v, scheme[0], scheme[1])
            rows.append(_row(aid, rid, f"{ttype}:{label}", formula, rtext,
                             label, "Alloy", ttype, prov, year, doi))

        # elements
        for el in _parse_elements_formula(formula):
            rows.append(_row(aid, "contains_element", "el:" + el.lower(),
                             formula, "contains element", el, "Alloy",
                             "Element", prov, year, doi))
    return rows


def _build_peivaste() -> list[dict]:
    df = pd.read_csv(_PEIV_CSV)
    # deduplicate to unique alloys (keep first occurrence)
    df = df.drop_duplicates(subset=["index"], keep="first").reset_index(drop=True)

    # element composition columns = valid element symbols present as columns
    el_cols = [c for c in df.columns if c in _ELEMENTS]

    desc = {
        "VEC": ("has_valence_electron_concentration",
                "has valence electron concentration", "vec_class", _VEC),
        "Enthalpy": ("has_mixing_enthalpy", "has mixing enthalpy",
                     "enthalpy_class", _ENTHALPY),
        "entropy": ("has_mixing_entropy", "has mixing entropy",
                    "entropy_class", _ENTROPY),
        "Melting_point_K": ("has_melting_point", "has melting point",
                            "melting_class", _MELTING),
        "Pauling_EN": ("has_electronegativity", "has electronegativity",
                       "electronegativity_class", _EN),
    }

    rows: list[dict] = []
    for i, r in df.iterrows():
        formula = str(r["index"]).strip()
        if not formula or formula.lower() == "nan":
            continue
        aid = "alloy:" + _norm(formula)
        prov = f"hea#peivaste:{i}"

        # phase
        phase = str(r.get("Phase", "") or "").strip()
        if phase and phase.lower() != "nan":
            rows.append(_row(aid, "has_phase", "phase:" + _norm(phase),
                             formula, "has phase", phase, "Alloy", "Phase",
                             prov, "", ""))

        # descriptors -> binned classes
        for col, (rid, rtext, ttype, scheme) in desc.items():
            v = _fnum(r.get(col))
            if v is None:
                continue
            label = _bin(v, scheme[0], scheme[1])
            rows.append(_row(aid, rid, f"{ttype}:{label}", formula, rtext,
                             label, "Alloy", ttype, prov, "", ""))

        # elements from composition
        for c in el_cols:
            v = _fnum(r.get(c))
            if v is not None and v > 0:
                rows.append(_row(aid, "contains_element", "el:" + c.lower(),
                                 formula, "contains element", c, "Alloy",
                                 "Element", prov, "", ""))
    return rows


def harvest_hea() -> None:
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(PROC, exist_ok=True)

    _download(_MPEA_URL, _MPEA_CSV)
    _download(_PEIV_URL, _PEIV_CSV)

    rows = _build_mpea() + _build_peivaste()
    assert rows, "no triples built — check raw downloads"

    cols = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
            "tail_text", "head_type", "tail_type", "source_domain",
            "provenance", "year", "doi"]
    df = pd.DataFrame(rows, columns=cols)

    # drop exact-duplicate edges (same head/rel/tail/provenance)
    df = df.drop_duplicates(
        subset=["head_id", "relation_id", "tail_id", "provenance"]
    ).reset_index(drop=True)

    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)

    # entities.tsv
    ent = pd.concat([
        df[["head_id", "head_text", "head_type"]].rename(
            columns={"head_id": "id", "head_text": "text", "head_type": "type"}),
        df[["tail_id", "tail_text", "tail_type"]].rename(
            columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}),
    ], ignore_index=True).drop_duplicates(subset=["id"]).sort_values("id")
    ent.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)

    # relations.tsv
    rel = df[["relation_id", "relation_text"]].drop_duplicates(
        subset=["relation_id"]).sort_values("relation_id")
    rel.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # report
    n_mpea = df["provenance"].str.startswith("hea#mpea").sum()
    n_peiv = df["provenance"].str.startswith("hea#peivaste").sum()
    n_doi = df["doi"].str.len().gt(0).sum()
    print(f"[hea] {len(df)} triples | {len(ent)} entities | {len(rel)} relations")
    print(f"  MPEA edges {n_mpea} | Peivaste edges {n_peiv} | with-doi {n_doi}")
    print(f"  relations: {sorted(rel['relation_id'])}")
    print(f"  entity types: {ent['type'].value_counts().to_dict()}")


if __name__ == "__main__":
    harvest_hea()
