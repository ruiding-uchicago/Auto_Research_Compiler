"""Phase 0 harvest — QMOF Database (id="qmof").

Source
------
QMOF Database, Rosen et al., figshare article 13147324 (v18).
    https://api.figshare.com/v2/articles/13147324
    file: qmof_database.zip  ->  qmof_database/qmof.csv   (20,372 MOFs)

Download (run once; the 392 MB zip is NOT committed):

    mkdir -p data/raw/qmof
    curl -L -o data/raw/qmof/qmof_database.zip \
        "https://ndownloader.figshare.com/files/59573735"
    unzip -o -j data/raw/qmof/qmof_database.zip \
        "qmof_database/qmof.csv" "qmof_database/README.md" -d data/raw/qmof

License
-------
CC-BY-4.0.  VERIFIED by reading the figshare API `license` field on article
13147324:
    "license": {"value": 1, "name": "CC BY 4.0",
                "url": "https://creativecommons.org/licenses/by/4.0/"}

Primary DOI: 10.6084/m9.figshare.13147324  (dataset)
Paper:       10.1016/j.matt.2021.02.015     (Rosen et al., Matter 2021)

LINEAGE — read this before using qmof in an ablation
----------------------------------------------------
QMOF is a HYBRID-provenance dataset and the two halves must not be conflated:

  * STRUCTURES are NOT independent.  Every input geometry comes from an
    upstream structure database, recorded per-row in `info.source`
    (CSD / CoRE MOF / hypothetical MOF generators / ToBaCCo ...).  ~91% of the
    entries are flagged `info.synthesized == True`, i.e. they descend from an
    experimentally reported crystal structure.  We keep this explicit in the
    graph via  (mof)-[has_structure_source]->(class:<source>)  and
    (mof)-[has_synthesis_status]->(class:synthesized|hypothetical)
    so the lineage is queryable rather than buried in a README.

  * DFT RESULTS *are* independent.  All electronic-structure numbers were
    recomputed by the QMOF authors with a single consistent VASP workflow
    (PBE-D3BJ geometry relaxation, then PBE / HLE17 / HSE06 / HSE06-10%HF
    single points).  They are NOT copied from CSD/CoRE MOF, which carry no
    DFT at all.

KG design
---------
Material-level (functional-independent) edges:
    (mof)-[contains_element]->(elem:<sym>)
    (mof)-[has_space_group]->(class:<symbol>)
    (mof)-[has_crystal_system]->(class:<system>)
    (mof)-[has_point_group]->(class:<pg>)
    (mof)-[has_topology]->(class:<rcsr code>)      MOFid topology, where assigned
    (mof)-[has_linker]->(mol:<SMILES>)             organic linker, where assigned
    (mof)-[has_structure_source]->(class:<src>)    LINEAGE
    (mof)-[has_synthesis_status]->(class:<status>) LINEAGE
    (mof)-[has_pore_limiting_diameter]->(bin:...)  quintile bins
    (mof)-[has_largest_cavity_diameter]->(bin:...) quintile bins
    (mof)-[has_density]->(bin:...)                 quintile bins

REIFIED CALCULATION EVENTS (spec section 4).  The band gap of a MOF depends
entirely on the exchange-correlation functional -- PBE vs HSE06 differ by
>1 eV routinely -- so the functional is a CONDITION, not part of the relation
name.  One event per (material, functional):

    (mof)-[has_calculation]->(meas:<qmof_id>_<functional>)
    (meas)-[used_method]->(class:<functional>)
    (meas)-[has_bandgap]->(bin:bandgap_...)
    (meas)-[has_gap_directness]->(class:direct_gap|indirect_gap)
    (meas)-[has_net_magnetic_moment]->(bin:net_magmom_...)

Binning
-------
  bandgap      physically meaningful semiconductor ranges (0/0-1/1-2/2-3/3-5/>5 eV)
  net magmom   physical (zero / <1 / 1-5 / >=5 mu_B)
  pld/lcd/density  QUINTILES fitted on the full 20,372-row table (edges printed
                   at run time and embedded in the bin labels)

Every edge carries year=2021 and doi=10.1016/j.matt.2021.02.015 (the dataset
citation -- the real, verifiable source of every edge).  Per-row `info.doi`
points at the *structure's* original paper, which is upstream provenance for
the geometry only, so it is recorded in `provenance`, never as the edge DOI.

Run:
    python -m data_pipeline.harvest_qmof
"""
from __future__ import annotations

import ast
import os
import re

import numpy as np
import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "qmof")
PROC = os.path.join(DATA_ROOT, "processed", "qmof")
CSV = os.path.join(RAW, "qmof.csv")

SOURCE_DOMAIN = "qmof"
DOI = "10.1016/j.matt.2021.02.015"
YEAR = "2021"

_ELEM_RE = re.compile(r"([A-Z][a-z]?)")

# (column-prefix, functional label shown in the graph)
FUNCTIONALS = [
    ("pbe", "PBE-D3BJ"),
    ("hle17", "HLE17//PBE-D3BJ"),
    ("hse06", "HSE06-D3BJ//PBE-D3BJ"),
    ("hse06_10hf", "HSE06-D3BJ-HF10//PBE-D3BJ"),
]


def _norm(s) -> str:
    """lowercase, collapse whitespace to '_', strip -- the house id convention."""
    return re.sub(r"\s+", "_", str(s).strip().lower())


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


# ---------------------------------------------------------------------------
# Binning
# ---------------------------------------------------------------------------
def _bandgap_bin(v):
    """Physically meaningful semiconductor ranges (eV)."""
    if v is None:
        return None
    if v <= 0.01:
        return "bandgap_0_0_ev", "metallic (0 eV)"
    if v < 1.0:
        return "bandgap_0_1_ev", "0-1 eV"
    if v < 2.0:
        return "bandgap_1_2_ev", "1-2 eV"
    if v < 3.0:
        return "bandgap_2_3_ev", "2-3 eV"
    if v < 5.0:
        return "bandgap_3_5_ev", "3-5 eV"
    return "bandgap_5_inf_ev", ">5 eV"


def _magmom_bin(v):
    """Net magnetic moment per cell (Bohr magnetons)."""
    if v is None:
        return None
    a = abs(v)
    if a < 0.1:
        return "net_magmom_0_0_mu_b", "nonmagnetic (0 mu_B)"
    if a < 1.0:
        return "net_magmom_0_1_mu_b", "0-1 mu_B"
    if a < 5.0:
        return "net_magmom_1_5_mu_b", "1-5 mu_B"
    return "net_magmom_5_inf_mu_b", ">5 mu_B"


def _quintile_binner(vals, prop: str, unit_id: str, unit_txt: str, nd: int = 2):
    """Return (fn, edges): value -> (bin_id, bin_text) using full-table quintiles."""
    a = np.asarray([x for x in vals if x is not None], dtype=float)
    e = np.quantile(a, [0.2, 0.4, 0.6, 0.8])
    lo, hi = float(a.min()), float(a.max())
    cuts = [lo] + [float(round(x, nd)) for x in e] + [hi]

    def fn(v):
        if v is None:
            return None
        k = int(np.searchsorted(e, v, side="right"))
        a_, b_ = cuts[k], cuts[k + 1]
        return (f"{prop}_{a_}_{b_}_{unit_id}".replace("-", "m").replace(".", "p"),
                f"{a_}-{b_} {unit_txt}")

    return fn, cuts


# ---------------------------------------------------------------------------
def _elements(formula: str) -> list[str]:
    return sorted(set(_ELEM_RE.findall(str(formula))))


def _linkers(cell) -> list[str]:
    """Parse the stringified python list in info.mofid.smiles_linkers."""
    if not isinstance(cell, str) or not cell.strip().startswith("["):
        return []
    try:
        v = ast.literal_eval(cell)
    except (ValueError, SyntaxError):
        return []
    out = []
    for s in v if isinstance(v, list) else []:
        s = str(s).strip()
        # SMILES are case-SENSITIVE (aromatic 'c' != aliphatic 'C'), so unlike
        # every other id here they are NOT lowercased -- doing so would merge
        # chemically distinct linkers. Whitespace-free, so still id-legal.
        if s and not re.search(r"\s", s) and len(s) <= 200:
            out.append(s)
    return sorted(set(out))


def build_triples(d: pd.DataFrame) -> pd.DataFrame:
    rows: list[tuple] = []

    def emit(hid, htext, htype, rel, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rel, tid, htext, rtext, ttext, htype, ttype,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    # --- fit quintile bins on the FULL table (stable, representative edges) ---
    pld_fn, pld_e = _quintile_binner([_num(v) for v in d["info.pld"]],
                                     "pore_limiting_diameter", "a", "A")
    lcd_fn, lcd_e = _quintile_binner([_num(v) for v in d["info.lcd"]],
                                     "largest_cavity_diameter", "a", "A")
    den_fn, den_e = _quintile_binner([_num(v) for v in d["info.density"]],
                                     "density", "g_cm3", "g/cm3")
    print(f"[bins] pld quintile edges     = {pld_e}")
    print(f"[bins] lcd quintile edges     = {lcd_e}")
    print(f"[bins] density quintile edges = {den_e}")

    # NB: iterate as dicts -- itertuples() mangles the dotted column names
    # ("info.formula" -> "_3"), which silently empties every lookup.
    for rec in d.to_dict("records"):
        qid = str(rec["qmof_id"])
        hid = f"mat:{_norm(qid)}"
        name = str(rec.get("name") or qid)
        htext = f"{rec.get('info.formula')} ({name})"
        prov = f"qmof#{qid}"
        # upstream structure paper -> provenance string only, never the edge DOI
        src_doi = rec.get("info.doi")
        if isinstance(src_doi, str) and src_doi.strip():
            prov = f"{prov}|structure_from:{src_doi.strip()}"

        M = "Material"

        for el in _elements(rec.get("info.formula")):
            emit(hid, htext, M, "contains_element", "contains element",
                 f"elem:{_norm(el)}", el, "Element", prov)

        for col, rel, rtext, pref in [
            ("info.symmetry.spacegroup", "has_space_group", "has space group", "spacegroup"),
            ("info.symmetry.spacegroup_crystal", "has_crystal_system", "has crystal system", "crystal_system"),
            ("info.symmetry.pointgroup", "has_point_group", "has point group", "point_group"),
            ("info.mofid.topology", "has_topology", "has topology", "topology"),
            ("info.source", "has_structure_source", "has structure source", "structure_source"),
        ]:
            v = rec.get(col)
            if isinstance(v, str) and v.strip() and v.strip().lower() != "nan":
                emit(hid, htext, M, rel, rtext,
                     f"class:{pref}_{_norm(v)}", v.strip(), "Class", prov)

        syn = rec.get("info.synthesized")
        if syn is not None and str(syn) != "nan":
            lab = "synthesized" if str(syn).strip().lower() in ("true", "1") else "hypothetical"
            emit(hid, htext, M, "has_synthesis_status", "has synthesis status",
                 f"class:synthesis_status_{lab}", lab, "Class", prov)

        for smi in _linkers(rec.get("info.mofid.smiles_linkers")):
            emit(hid, htext, M, "has_linker", "has linker",
                 f"mol:{smi}", smi, "Molecule", prov)

        for col, fn, rel, rtext in [
            ("info.pld", pld_fn, "has_pore_limiting_diameter", "has pore limiting diameter"),
            ("info.lcd", lcd_fn, "has_largest_cavity_diameter", "has largest cavity diameter"),
            ("info.density", den_fn, "has_density", "has density"),
        ]:
            b = fn(_num(rec.get(col)))
            if b:
                emit(hid, htext, M, rel, rtext, f"bin:{b[0]}", b[1], "Bin", prov)

        # ---- reified per-functional calculation events ----
        for key, label in FUNCTIONALS:
            gap = _num(rec.get(f"outputs.{key}.bandgap"))
            if gap is None:
                continue                      # this functional was not run for this MOF
            mid = f"meas:{_norm(qid)}_{key}"
            mtext = f"{name} {label} calculation"
            emit(hid, htext, M, "has_calculation", "has calculation",
                 mid, mtext, "Calculation", prov)
            emit(mid, mtext, "Calculation", "used_method", "used method",
                 f"class:functional_{_norm(label)}", label, "Class", prov)

            b = _bandgap_bin(gap)
            if b:
                emit(mid, mtext, "Calculation", "has_bandgap", "has bandgap",
                     f"bin:{b[0]}", b[1], "Bin", prov)

            dg = rec.get(f"outputs.{key}.directgap")
            if dg is not None and str(dg) != "nan":
                lab = "direct_gap" if str(dg).strip().lower() in ("true", "1") else "indirect_gap"
                emit(mid, mtext, "Calculation", "has_gap_directness", "has gap directness",
                     f"class:{lab}", lab.replace("_", " "), "Class", prov)

            b = _magmom_bin(_num(rec.get(f"outputs.{key}.net_magmom")))
            if b:
                emit(mid, mtext, "Calculation", "has_net_magnetic_moment",
                     "has net magnetic moment", f"bin:{b[0]}", b[1], "Bin", prov)

    df = pd.DataFrame(rows, columns=COLUMNS + ["year", "doi"])
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    return df


def harvest_qmof() -> dict:
    if not os.path.exists(CSV):
        raise SystemExit(f"missing {CSV} — see the download command in this file's docstring")
    d = pd.read_csv(CSV, low_memory=False)
    print(f"[load] {len(d)} QMOF entries")
    df = build_triples(d)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[qmof] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:30} {n}")
    return stats


if __name__ == "__main__":
    harvest_qmof()
