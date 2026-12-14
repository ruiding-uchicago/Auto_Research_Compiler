"""DASH (Ding et al., Sci. Adv. 2024, 10.1126/sciadv.adr9038) — OER electrocatalysts.

DASH = "Data mining, Active learning, domain adaptation, Self-driving, Heterogeneous"
catalyst discovery for the Oxygen Evolution Reaction (OER). The repo's machine-
learning databases are two literature-mined property tables (NEAR / materials-device):

  OER_activity.csv   (~1847 catalyst records, overpotential @10 mA/cm^2)
  OER_stability.csv  (~453  catalyst records, log decay rate mV/h)

Each row is one catalyst sample: up to four metal dopants + their precursor
proportions, hydrothermal/annealing synthesis conditions (binary flags +
continuous settings), electrode/electrolyte test conditions, bibliometric
provenance (journal/country), and the measured electrochemical performance.

Mapping (property-table -> literal-tail triples, like perovskite.py / thermoelectric.py):
  head = catalyst sample (dash:act:{i} / dash:sta:{i})
  - Metal_Dopant_1..4            -> contains_element -> Element        (shared categorical tails)
  - 0/1 synthesis/test flags     -> uses_<flag>      -> Condition:yes  (emitted only when =1)
  - continuous synth/test cols   -> has_<col>        -> quartile bucket (very-low..very-high)
  - Overpotential / Log DecayRate-> has_<perf>       -> quartile bucket
  - Journal / Country            -> published_in_journal / from_country (provenance entities)
"""
from __future__ import annotations

import glob
import os

import pandas as pd

from ..io_utils import git_clone
from ..schema import COLUMNS

# repo path relative to raw_dir (raw_dir = data/raw/dash)
_DBDIR = os.path.join(
    "source",
    "Machine Learning Script and Databases",
    "Machine Learning Databases and Script",
    "Domain Knowledge Database Preprocessing",
)
REPO_URL = "https://github.com/ruiding-uchicago/DASH"


def download(raw_dir, meta):
    """Clone the public source repository into <raw_dir>/source."""
    git_clone(REPO_URL, os.path.join(raw_dir, "source"))


TABLES = [
    ("act", os.path.join(_DBDIR, "Activity", "OER_activity.csv"), "OER_activity"),
    ("sta", os.path.join(_DBDIR, "Stability", "OER_stability.csv"), "OER_stability"),
]

ELEMENT_COLS = ["Metal_Dopant_1", "Metal_Dopant_2", "Metal_Dopant_3", "Metal_Dopant_4"]

# 0/1 flag columns -> (relation, short condition label). Emitted only when value == 1,
# so every present flag shares one "Condition:<label>=yes" tail node (KGE-useful).
FLAG_COLS = {
    "Hydrothermal Still/Strring (0/1)": ("uses_hydrothermal_stirring", "hydrothermal_stirring"),
    "Hydrothermal Strong Reductant in Liquid (0/1)": ("uses_strong_reductant", "strong_reductant"),
    "Hydrothermal Weak Reductant in Liquid (0/1)": ("uses_weak_reductant", "weak_reductant"),
    "Mixed in Solid or Liquid (0/1)": ("mixed_in_liquid", "mixed_in_liquid"),
    "Annealing Still/Strring (0/1)": ("uses_annealing_stirring", "annealing_stirring"),
    "Annealing Atomosphere Inert (0/1)": ("uses_inert_atmosphere", "inert_atmosphere"),
    "Annealing Atomosphere Reductive (0/1)": ("uses_reductive_atmosphere", "reductive_atmosphere"),
    "Post-processing Acid Wash etc. (0/1)": ("uses_acid_wash", "acid_wash"),
    "Support is not Carbon (0/1)": ("support_is_not_carbon", "non_carbon_support"),
    "Electrode Type_Glassy Carbon/Carbon Paper or Ti Mesh (0/1)": ("uses_carbon_paper_electrode", "carbon_paper_or_ti_mesh"),
}

# continuous columns -> (relation, tail_type label)
CONT_COLS = {
    "Hydrothermal Temperature (Celcius degree)": ("has_hydrothermal_temperature", "HydrothermalTemp"),
    "Hydrothermal Time (min)": ("has_hydrothermal_time", "HydrothermalTime"),
    "Annealing Temperature (Celcius Degree)": ("has_annealing_temperature", "AnnealTemp"),
    "Annealing Time (min)": ("has_annealing_time", "AnnealTime"),
    "Catalyst Loading (mg cm -2)": ("has_catalyst_loading", "CatalystLoading"),
    "Electrolyte Proton Concentration (M)": ("has_electrolyte_proton_concentration", "ProtonConc"),
}

# performance targets -> (relation, tail_type label)
PERF_COLS = {
    "Overpotential (mV @10 mA cm-2)": ("has_overpotential", "Overpotential"),
    "Log (Decay Rate) (mV/h)": ("has_log_decay_rate", "LogDecayRate"),
}

PROVENANCE_COLS = {
    "Journal": ("published_in_journal", "Journal"),
    "Country": ("from_country", "Country"),
}

_QLABELS = ["very-low", "low", "high", "very-high"]


def _slug(s: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in str(s).strip().lower()).strip("_")


def _load(path: str) -> pd.DataFrame:
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(path, encoding=enc)
        except UnicodeDecodeError:
            continue
    # last resort: replace undecodable bytes
    return pd.read_csv(path, encoding="utf-8", encoding_errors="replace")


def _qbucket(series: pd.Series) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce")
    valid = s.dropna()
    if valid.nunique() < 2:
        return pd.Series([None] * len(s), index=s.index)
    q1, q2, q3 = valid.quantile([.25, .5, .75]).values
    return s.map(lambda v: None if pd.isna(v) else
                 _QLABELS[0] if v < q1 else _QLABELS[1] if v < q2 else
                 _QLABELS[2] if v < q3 else _QLABELS[3])


def parse(raw_dir, meta) -> pd.DataFrame:
    rows: list[tuple] = []

    for tag, rel_path, fname in TABLES:
        path = os.path.join(raw_dir, rel_path)
        if not os.path.exists(path):
            # tolerate alternate clone layout (e.g. raw_dir already pointing at repo)
            hits = glob.glob(os.path.join(raw_dir, "**", os.path.basename(rel_path)), recursive=True)
            if not hits:
                continue
            path = hits[0]
        df = _load(path).reset_index(drop=True)

        def emit(i, rel, val, ttype, tail_slug=None):
            if val is None or (isinstance(val, float) and pd.isna(val)):
                return
            v = str(val).strip()
            if not v or v.lower() in ("nan", "none", "na"):
                return
            ts = tail_slug if tail_slug is not None else v
            rows.append((
                f"dash:{tag}:{i}", rel, f"{ttype}:{ts}",
                f"OER-catalyst-{tag}-{i}", rel.replace("_", " "), v,
                "OERCatalyst", ttype, "dash", f"dash:{fname}#{i}",
            ))

        # 1) elements (shared categorical tail nodes)
        for col in ELEMENT_COLS:
            if col not in df.columns:
                continue
            for i, val in df[col].items():
                emit(i, "contains_element", val, "Element", tail_slug=str(val).strip())

        # 2) 0/1 flags -> emit only when truthy
        for col, (rel, label) in FLAG_COLS.items():
            if col not in df.columns:
                continue
            on = pd.to_numeric(df[col], errors="coerce").fillna(0) >= 1
            for i in df.index[on]:
                emit(i, rel, "yes", "Condition", tail_slug=f"{label}=yes")

        # 3) continuous synthesis/test -> quartile buckets
        for col, (rel, ttype) in CONT_COLS.items():
            if col not in df.columns:
                continue
            for i, b in _qbucket(df[col]).items():
                emit(i, rel, b, ttype)

        # 4) performance targets -> quartile buckets
        for col, (rel, ttype) in PERF_COLS.items():
            if col not in df.columns:
                continue
            for i, b in _qbucket(df[col]).items():
                emit(i, rel, b, ttype)

        # 5) provenance (journal/country) as shared categorical tails
        for col, (rel, ttype) in PROVENANCE_COLS.items():
            if col not in df.columns:
                continue
            for i, val in df[col].items():
                emit(i, rel, val, ttype, tail_slug=_slug(val))

    return pd.DataFrame(rows, columns=COLUMNS)
