"""InCrEDible-MaT-GO (Ding et al., ACS Catal. 2023) — electrocatalyst literature KG (NEAR).

The repo is a data-science *workflow*, not a pre-serialised graph, but its core
asset is a hand-curated literature database under "Bibliometric Interconnected
Network Graph/": one CSV per (electrolyte x reaction) cell — Acid/Alkaline/Neutral
x OER/HER/ORR (8 files, ~7.2k papers). Each row is one catalyst paper with up to
8 constituent Elements, ~50 boolean Judge_* descriptors (morphology / material
class / synthesis route), journal, country, and an overpotential (OVP) / ORR
half-wave-potential (HWP) value.

We build a connected KG centred on catalyst (paper) nodes:
    paper --contains_element-->     Element   (shared across all papers; the glue)
    paper --studied_for_reaction--> Reaction  (OER/HER/ORR)
    paper --tested_in_electrolyte-> Electrolyte (Acid/Alkaline/Neutral)
    paper --has_<descriptor>------> Descriptor (one shared node per active Judge_* flag)
    paper --published_in---------->  Journal
    paper --from_country---------->  Country
    paper --has_overpotential-----> OverpotentialClass (quartile bucket of OVP/HWP)

and reuse the same Element nodes to lay in the authors' native element
co-occurrence graph (the per-folder Coexistence.csv):
    Element --coexists_with-------> Element  (undirected, frequency-filtered)

so the property-table subgraph and the element graph share entities. The Judge_*
flags expand to a handful of relation types; that vocabulary is fixed and small,
so no relation-frequency filter is needed for them. The co-occurrence edges do get
a MIN_COEXIST threshold to drop one-off element pairings.
"""
from __future__ import annotations

import glob
import os
import re

import pandas as pd

from ..io_utils import git_clone
from ..schema import COLUMNS

# Folder holding the curated literature database (the graph asset of the repo).
REPO_URL = "https://github.com/ruiding-uchicago/InCrEDible-MaT-GO"


def download(raw_dir, meta):
    """Clone the public source repository into <raw_dir>/source."""
    git_clone(REPO_URL, os.path.join(raw_dir, "source"))


SUBDIR = os.path.join("source", "Bibliometric Interconnected Network Graph")

# Drop element co-occurrence pairs seen fewer than this many times (long noisy tail).
MIN_COEXIST = 5

# Per-row "no element" marker used in the Element_1..8 columns. NB: only the literal
# string "None" is empty here — "Na" is sodium and must be kept.
NULL_TOKENS = {"none", "", "nan", "null"}

# Judge_<flag> -> (relation_id, descriptor category for tail_type). Grouping the
# 50 boolean descriptors into morphology / material-class / synthesis keeps the
# relation vocabulary interpretable.
MORPHOLOGY = {
    "Nanoparticles", "3D", "2D", "1D", "Urchin", "QD", "Hollow", "Core_Shell",
    "Film", "Amorphous", "heterostructures",
}
SYNTHESIS = {
    "Template", "Ultrasound", "Plasma", "Molten", "Co_Precipitation", "Electrospin",
    "Hydrothermal", "Microwave", "Spray", "Phys_Chem_Deposition", "Light_Deposition",
    "Electrochemical_Deposition", "Electrochemical_Corrosion", "Etching", "Sol_Gel",
}
# everything else under Judge_ is treated as a material class / motif.

REACTIONS = {"OER", "HER", "ORR"}
ELECTROLYTES = {"Acid", "Alkaline", "Neutral"}


def _norm_token(v) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    if not s or s.lower() in NULL_TOKENS:
        return None
    return s


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s).strip().lower()).strip("_")


def _descriptor_meta(flag: str):
    """Map a Judge_<flag> suffix to (relation_id, tail_type, readable label)."""
    label = flag.replace("_", " ")
    if flag in MORPHOLOGY:
        return "has_morphology", "Morphology", label
    if flag in SYNTHESIS:
        return "synthesized_by", "SynthesisMethod", label
    return "has_material_class", "MaterialClass", label


def _parse_folder(name: str):
    """'Acid OER' -> ('Acid', 'OER'); tolerant of word order / casing."""
    elec = reac = None
    for tok in name.split():
        t = tok.strip().capitalize()
        if t in ELECTROLYTES:
            elec = t
        u = tok.strip().upper()
        if u in REACTIONS:
            reac = u
    return elec, reac


def _qbuckets(s: pd.Series):
    """Quartile labels over numeric values (None for NaN). Shared low->high tails."""
    s = pd.to_numeric(s, errors="coerce")
    valid = s.dropna()
    if valid.empty:
        return [None] * len(s)
    q1, q2, q3 = valid.quantile([.25, .5, .75]).values
    labels = ["very-low", "low", "high", "very-high"]

    def lab(v):
        if pd.isna(v):
            return None
        return (labels[0] if v < q1 else labels[1] if v < q2 else
                labels[2] if v < q3 else labels[3])
    return [lab(v) for v in s]


def parse(raw_dir, meta) -> pd.DataFrame:
    base = os.path.join(raw_dir, SUBDIR)
    rows = []

    # ---- shared node id/text/type helpers (entities are deduped by schema writer) ----
    def elem_id(sym):
        return f"matgo:element:{sym}"

    def emit(h_id, rel, t_id, h_txt, t_txt, h_type, t_type, prov):
        rows.append((h_id, rel, t_id, h_txt, rel.replace("_", " "), t_txt,
                     h_type, t_type, "matgo", prov))

    for folder in sorted(glob.glob(os.path.join(base, "*"))):
        if not os.path.isdir(folder):
            continue
        fname = os.path.basename(folder)
        elec, reac = _parse_folder(fname)

        # main per-paper database for this (electrolyte x reaction) cell
        mains = [p for p in glob.glob(os.path.join(folder, "*.csv"))
                 if os.path.basename(p) not in ("Coexistence.csv", "Occurence_Element_Total.csv")]
        for mp in mains:
            # keep_default_na=False so the literal strings "None"/"NaN" stay intact
            df = pd.read_csv(mp, dtype=str, keep_default_na=False)
            df.columns = [c.lstrip("﻿").strip() for c in df.columns]
            cell = _slug(fname)

            # performance column: OER/HER use *_OVP, ORR uses *_HWP (half-wave pot.)
            ovp_col = None
            if elec:
                for suff in ("_OVP", "_HWP"):
                    cand = f"{elec}{suff}"
                    if cand in df.columns:
                        ovp_col = cand
                        break
            ovp_bucket = _qbuckets(df[ovp_col]) if ovp_col else [None] * len(df)

            judge_cols = [c for c in df.columns if c.startswith("Judge_")]
            elem_cols = [c for c in df.columns if re.fullmatch(r"Element_\d+", c)]

            for i in range(len(df)):
                pid = f"matgo:paper:{cell}:{i}"
                doi = _norm_token(df["DOI"].iat[i]) if "DOI" in df.columns else None
                ptxt = f"{fname} catalyst paper" + (f" (DOI {doi})" if doi else f" #{i}")
                prov = f"matgo:{cell}#{i}" + (f":doi={doi}" if doi else "")

                # reaction / electrolyte context (shared nodes)
                if reac:
                    emit(pid, "studied_for_reaction", f"matgo:reaction:{reac}",
                         ptxt, reac, "Catalyst", "Reaction", prov)
                if elec:
                    emit(pid, "tested_in_electrolyte", f"matgo:electrolyte:{elec}",
                         ptxt, elec, "Catalyst", "Electrolyte", prov)

                # constituent elements (shared Element nodes — the connective tissue)
                for ec in elem_cols:
                    sym = _norm_token(df[ec].iat[i])
                    if sym:
                        emit(pid, "contains_element", elem_id(sym),
                             ptxt, sym, "Catalyst", "Element", prov)

                # boolean descriptors that are switched on ("1")
                for jc in judge_cols:
                    if str(df[jc].iat[i]).strip() == "1":
                        flag = jc[len("Judge_"):]
                        rel, ttype, label = _descriptor_meta(flag)
                        emit(pid, rel, f"matgo:{_slug(ttype)}:{_slug(flag)}",
                             ptxt, label, "Catalyst", ttype, prov)

                # bibliometric context
                jrnl = _norm_token(df["Journal_Name"].iat[i]) if "Journal_Name" in df.columns else None
                if jrnl:
                    emit(pid, "published_in", f"matgo:journal:{_slug(jrnl)}",
                         ptxt, jrnl.title(), "Catalyst", "Journal", prov)
                ctry = _norm_token(df["Country"].iat[i]) if "Country" in df.columns else None
                if ctry:
                    emit(pid, "from_country", f"matgo:country:{_slug(ctry)}",
                         ptxt, ctry, "Catalyst", "Country", prov)

                # bucketed performance
                b = ovp_bucket[i]
                if b is not None:
                    emit(pid, "has_overpotential", f"matgo:overpotential:{b}",
                         ptxt, b, "Catalyst", "OverpotentialClass", prov)

        # ---- native element co-occurrence graph for this cell ----
        cx = os.path.join(folder, "Coexistence.csv")
        if os.path.exists(cx):
            cdf = pd.read_csv(cx)
            cdf = cdf.rename(columns={c: c.strip() for c in cdf.columns})
            need = {"Element_Type_1", "Element_Type_2", "Coexistence_num"}
            if need.issubset(cdf.columns):
                for _, r in cdf.iterrows():
                    a = _norm_token(r["Element_Type_1"])
                    bb = _norm_token(r["Element_Type_2"])
                    n = pd.to_numeric(r["Coexistence_num"], errors="coerce")
                    if not a or not bb or a == bb or pd.isna(n) or n < MIN_COEXIST:
                        continue
                    # undirected: store one orientation (sorted) to avoid mirror dupes
                    lo, hi = sorted([a, bb])
                    emit(elem_id(lo), "coexists_with", elem_id(hi),
                         lo, hi, "Element", "Element",
                         f"matgo:coexistence:{_slug(fname)}:n={int(n)}")

    df = pd.DataFrame(rows, columns=COLUMNS)
    return df.reset_index(drop=True)
