"""Phase-0 harvester — CoRE MOF 2024 (SI subset) porosity/texture KG (id="core_mof").

Source
------
"Computation-Ready Experimental Metal-Organic Framework (CoRE MOF) 2024 Dataset",
Zenodo record 15055758.  Three property CSVs are used:

    ASR_data_SI_20250204.csv   1,372 structures (All Solvent Removed)
    FSR_data_SI_20250204.csv   1,192 structures (Free Solvent Removed)
    ION_data_SI_20250204.csv     100 structures (ions retained)
                              = 2,664 structures, all with `Source == "SI"`

LICENCE / REDISTRIBUTION SCOPE — read this before extending the harvest
----------------------------------------------------------------------
Zenodo record 15055758 metadata (verified 2026-07-18 via
`GET https://zenodo.org/api/records/15055758`) reports `license: {"id": "cc-by-4.0"}`.

CoRE MOF 2024 is assembled from two provenance streams: structures taken from the
Cambridge Structural Database, and structures digitised from publication
Supporting Information.  **Only the second stream is harvested here.**  Every row
used carries `Source == "SI"` — verified in code by an assertion, not by trust —
so nothing in this KG is CSD-derived and no CCDC licence is implicated.  The
larger CSD-derived subset (which is what takes CoRE MOF 2024 to its ~8,300-MOF
headline count) is deliberately NOT downloaded and NOT converted.  Do not "fix"
the row count by adding it.

What the numbers actually are (provenance, for the lineage audit)
-----------------------------------------------------------------
* Geometric/textural properties (LCD, PLD, density, ASA, pore volume, void
  fraction) — computed with Zeo++ on the experimental structure.  Experimental
  structure, computed descriptor.
* Heat capacity at 300/350/400 K — ML-PREDICTED (GCNN surrogate), not calorimetry.
* Thermal / water / solvent stability — ML-PREDICTED scores, not measurements.
* Topology, space group (Hall symbol), catenation, metal types, open-metal-site
  flags — computed by structure analysis of the experimental structure.
Relation names carry `_score` / the docstring flags the predicted ones; none of
them are presented as measured values.

KG design
---------
    (Material)-[contains_metal]->(Element)              comma-split 'Metal Types'
    (Material)-[has_open_metal_site_of]->(Element)      'OMS Types'
    (Material)-[has_open_metal_sites]->(Class)          yes / no
    (Material)-[has_linker]->(Molecule)                 carbon-bearing MOFid-v1 fragments,
                                                        emitted as `mol:<SMILES>` and named
                                                        `has_linker` to match the qmof KG --
                                                        413 linkers join across the two
    (Material)-[has_topology]->(Class)                  RCSR symbol, e.g. pcu / sql
    (Material)-[has_space_group]->(Class)               Hall symbol
    (Material)-[has_structure_dimension]->(Class)       2D / 3D
    (Material)-[has_catenation]->(Class)                interpenetration degree
    (Material)-[derived_by_solvent_removal]->(Class)    ASR / FSR / ION protocol
    (Material)-[has_henry_coefficient_class]->(Class)   CO2 KH class
    (Material)-[has_largest_cavity_diameter|has_pore_limiting_diameter|has_density
               |has_accessible_surface_area|has_pore_volume|has_void_fraction
               |has_thermal_stability|has_water_stability_score
               |has_solvent_stability_score]->(Bin)

Heat capacity is REIFIED (harvest conventions §4) — it is reported at three temperatures, which
is exactly the case the spec forbids baking into relation ids:

    (Material)-[has_measurement]->(Measurement)
    (Measurement)-[measures_property]->(Class)    heat capacity
    (Measurement)-[at_temperature]->(Bin)         300 / 350 / 400 K
    (Measurement)-[has_value_bin]->(Bin)
    (Measurement)-[used_method]->(Class)          ML-predicted heat capacity

Binning
-------
* pore diameters (LCD, PLD) — PHYSICAL edges on the IUPAC-ish pore scale
  (<4, 4–6, 6–8, 8–12, 12–20, >20 Å; 20 Å is the micro/meso boundary).
* thermal stability — PHYSICAL edges in °C (<200, 200–300, 300–400, 400–500, >500).
* heat-capacity temperature — the three discrete reported temperatures.
* density, surface area, pore volume, void fraction, heat-capacity value, and the
  two 0–1 stability scores — QUARTILES of this KG's own distribution.

Provenance / year / doi
-----------------------
provenance = "core_mof#<coreid>".  `doi` and `year` are the DOI and year of the
publication whose SI the structure came from — genuine per-row fields of the
source (100 % / 99 % coverage), not fabricated.

Run:
    python -m data_pipeline.harvest_core_mof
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

_KG = "core_mof"
_RAW_DIR = os.path.join(RAW, _KG)
_OUT_DIR = os.path.join(PROC, _KG)
_ZENODO = "https://zenodo.org/records/15055758/files/{}?download=1"
_SUBSETS = {
    "ASR_data_SI_20250204.csv": ("all_solvent_removed", "all solvent removed"),
    "FSR_data_SI_20250204.csv": ("free_solvent_removed", "free solvent removed"),
    "ION_data_SI_20250204.csv": ("ions_retained", "ions retained"),
}

COLUMNS = ["head_id", "relation_id", "tail_id",
           "head_text", "relation_text", "tail_text",
           "head_type", "tail_type", "source_domain", "provenance", "year", "doi"]


def download() -> None:
    os.makedirs(_RAW_DIR, exist_ok=True)
    for name in _SUBSETS:
        p = os.path.join(_RAW_DIR, name)
        if os.path.exists(p) and os.path.getsize(p) > 10_000:
            continue
        if requests is None:
            raise RuntimeError(f"requests unavailable and {name} not cached")
        r = requests.get(_ZENODO.format(name), timeout=300)
        r.raise_for_status()
        with open(p, "wb") as f:
            f.write(r.content)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _slug(s) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s).lower().replace("-", "neg")).strip("_")


def _symbol_slug(s) -> str:
    """Crystallographic symbol -> id fragment; '-' and '/' preserved."""
    return re.sub(r"[^a-z0-9/_.-]+", "", str(s).strip().lower())


def _sig(x: float) -> str:
    if x == 0:
        return "0"
    a = abs(x)
    d = 2 if a >= 10 else (3 if a >= 1 else 4)
    return f"{x:.{d}g}".replace("+", "").replace("e0", "e")


def quantile_bins(series: pd.Series, prop: str, unit: str, n: int = 4):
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


def edge_bins(series: pd.Series, edges, labels, prop: str, unit: str):
    idx = pd.cut(pd.to_numeric(series, errors="coerce"), bins=edges, labels=False,
                 include_lowest=True, right=False)
    uslug = re.sub(r"[^a-z0-9]+", "_", unit.lower()).strip("_")
    pretty = prop.replace("_", " ")
    ids, texts = [], []
    for i in idx:
        if pd.isna(i):
            ids.append(None); texts.append(None); continue
        lo, hi = labels[int(i)]
        ids.append(f"bin:{prop}_{_slug(lo)}_{_slug(hi)}_{uslug}")
        texts.append(f"{pretty} {lo} to {hi} {unit}")
    return ids, texts


_PORE_EDGES = [-np.inf, 4, 6, 8, 12, 20, np.inf]
_PORE_LABELS = [("0", "4"), ("4", "6"), ("6", "8"), ("8", "12"),
                ("12", "20"), ("20", "max")]
_TSTAB_EDGES = [-np.inf, 200, 300, 400, 500, np.inf]
_TSTAB_LABELS = [("0", "200"), ("200", "300"), ("300", "400"),
                 ("400", "500"), ("500", "max")]

# quartile-binned columns: (column, relation_id, relation_text, prop, unit)
_QUART = [
    ("Density (g/cm3)", "has_density", "has density", "density", "g/cm3"),
    ("ASA (m2/g)", "has_accessible_surface_area", "has accessible surface area",
     "accessible_surface_area", "m2/g"),
    ("PV (cm3/g)", "has_pore_volume", "has pore volume", "pore_volume", "cm3/g"),
    ("VF", "has_void_fraction", "has void fraction", "void_fraction", "fraction"),
    ("Water_stability", "has_water_stability_score", "has water stability score",
     "water_stability_score", "score"),
    ("Solvent_stability", "has_solvent_stability_score", "has solvent stability score",
     "solvent_stability_score", "score"),
]
_HEAT_COLS = [("Heat_capacity@300K (J/g/K)", 300), ("Heat_capacity@350K (J/g/K)", 350),
              ("Heat_capacity@400K (J/g/K)", 400)]

_METAL_RE = re.compile(r"[A-Z][a-z]?")


def _linkers(mofid) -> list[str]:
    """Carbon-bearing organic fragments of a MOFid-v1 string.

    MOFid-v1 looks like '<smiles>.<smiles>.[Cu] MOFid-v1.sql.cat1;<name>'.
    Inorganic SBU fragments ('F[Zr](F)F', '[Zn][O]([Zn])([Zn])[Zn]') carry no
    carbon and are dropped — only the organic linkers are emitted.
    """
    tok = str(mofid).split(" ")[0]
    out = []
    for frag in tok.split("."):
        if not frag or frag in ("nan", "ERROR"):
            continue
        if not re.search(r"C(?![a-z])|c|\[C", frag):
            continue
        if frag not in out:
            out.append(frag)
    return out


def parse() -> pd.DataFrame:
    frames = []
    for name, (pid, ptext) in _SUBSETS.items():
        d = pd.read_csv(os.path.join(_RAW_DIR, name))
        # HARD GUARD: only publication-SI-derived rows may enter this KG.
        assert (d["Source"] == "SI").all(), f"{name} contains non-SI (CSD-derived) rows"
        d["_protocol_id"], d["_protocol_text"] = pid, ptext
        frames.append(d)
    a = pd.concat(frames, ignore_index=True)
    assert a["coreid"].is_unique, "coreid collision across subsets"

    pore = {
        "has_largest_cavity_diameter": ("has largest cavity diameter",)
        + edge_bins(a["LCD (Å)"], _PORE_EDGES, _PORE_LABELS, "largest_cavity_diameter", "A"),
        "has_pore_limiting_diameter": ("has pore limiting diameter",)
        + edge_bins(a["PLD (Å)"], _PORE_EDGES, _PORE_LABELS, "pore_limiting_diameter", "A"),
        "has_thermal_stability": ("has thermal stability",)
        + edge_bins(a["Thermal_stability (℃)"], _TSTAB_EDGES, _TSTAB_LABELS,
                    "thermal_stability", "C"),
    }
    for col, rid, rtext, prop, unit in _QUART:
        pore[rid] = (rtext,) + quantile_bins(a[col], prop, unit)

    # Heat capacity: ONE shared value scale across all three temperatures — binning
    # each temperature against its own quartiles would make the bins incomparable
    # and would hide the (real) rise of Cp with T.  Quantiles are therefore taken
    # over the pooled 300/350/400 K values and then sliced back per temperature.
    nrec = len(a)
    hc_all = pd.concat([pd.to_numeric(a[c], errors="coerce") for c, _ in _HEAT_COLS],
                       ignore_index=True)
    hc_ids, hc_texts = quantile_bins(hc_all, "heat_capacity", "J/g/K")
    hc_bins = {c: (hc_ids[k * nrec:(k + 1) * nrec], hc_texts[k * nrec:(k + 1) * nrec])
               for k, (c, _) in enumerate(_HEAT_COLS)}

    rows: list[tuple] = []

    def emit(hid, htext, rid, rtext, tid, ttext, htype, ttype, prov, yr, doi):
        rows.append((hid, rid, tid, htext, rtext, ttext, htype, ttype,
                     _KG, prov, yr, doi))

    for n in range(len(a)):
        r = a.iloc[n]
        core = str(r["coreid"]).strip()
        hid, htext = f"mat:{_slug(core)}", core
        prov = f"core_mof#{core}"
        yr = pd.to_numeric(r["Year"], errors="coerce")
        yr = int(yr) if pd.notna(yr) else None
        doi = str(r["DOI"]) if pd.notna(r["DOI"]) else ""

        for m in _METAL_RE.findall(str(r["Metal Types"]).replace(",", "")):
            emit(hid, htext, "contains_metal", "contains metal",
                 f"elem:{m.lower()}", m, "Material", "Element", prov, yr, doi)

        oms = str(r["Has OMS"]).strip().lower()
        if oms in ("yes", "no"):
            emit(hid, htext, "has_open_metal_sites", "has open metal sites",
                 f"class:open_metal_sites_{oms}",
                 f"open metal sites: {oms}", "Material", "Class", prov, yr, doi)
        if pd.notna(r["OMS Types"]):
            for m in _METAL_RE.findall(str(r["OMS Types"]).replace(",", "")):
                emit(hid, htext, "has_open_metal_site_of", "has open metal site of",
                     f"elem:{m.lower()}", m, "Material", "Element", prov, yr, doi)

        for lk in _linkers(r["mofid-v1"]):
            emit(hid, htext, "has_linker", "has linker",
                 f"mol:{lk}", lk, "Material", "Molecule", prov, yr, doi)

        topo = str(r["topology(AllNodes)"]).strip()
        if topo and topo not in ("nan", "unnamed", "MISMATCH", "ERROR"):
            emit(hid, htext, "has_topology", "has topology",
                 f"class:topology_{_slug(topo)}", f"{topo} topology",
                 "Material", "Class", prov, yr, doi)

        hall = str(r["hall"]).strip()
        if hall and hall != "nan":
            emit(hid, htext, "has_space_group", "has space group",
                 f"class:spacegroup_{_symbol_slug(hall)}", f"Hall space group {hall}",
                 "Material", "Class", prov, yr, doi)

        dim = pd.to_numeric(r["structure_dimension"], errors="coerce")
        if pd.notna(dim):
            emit(hid, htext, "has_structure_dimension", "has structure dimension",
                 f"class:dimension_{int(dim)}d", f"{int(dim)}D framework",
                 "Material", "Class", prov, yr, doi)

        cat = pd.to_numeric(r["catenation"], errors="coerce")
        if pd.notna(cat):
            emit(hid, htext, "has_catenation", "has catenation",
                 f"class:catenation_{int(cat)}", f"catenation degree {int(cat)}",
                 "Material", "Class", prov, yr, doi)

        emit(hid, htext, "derived_by_solvent_removal", "derived by solvent removal",
             f"class:{r['_protocol_id']}", r["_protocol_text"],
             "Material", "Class", prov, yr, doi)

        kh = str(r["KH_Classes"]).strip()
        if kh and kh not in ("nan", "unknown"):
            emit(hid, htext, "has_henry_coefficient_class", "has henry coefficient class",
                 f"class:henry_{_slug(kh)}", f"{kh.replace('_', ' ')} CO2 adsorption",
                 "Material", "Class", prov, yr, doi)

        for rid, (rtext, ids, texts) in pore.items():
            if ids[n] is None:
                continue
            emit(hid, htext, rid, rtext, ids[n], texts[n], "Material", "Bin", prov, yr, doi)

        # reified, ML-predicted heat capacity at three temperatures
        for col, T in _HEAT_COLS:
            bid, btext = hc_bins[col][0][n], hc_bins[col][1][n]
            if bid is None:
                continue
            mid = f"meas:core_mof_{_slug(core)}_cp_{T}k"
            mtext = f"predicted heat capacity of {core} at {T} K"
            emit(hid, htext, "has_measurement", "has measurement",
                 mid, mtext, "Material", "Measurement", prov, yr, doi)
            emit(mid, mtext, "measures_property", "measures property",
                 "class:heat_capacity", "heat capacity", "Measurement", "Class", prov, yr, doi)
            emit(mid, mtext, "at_temperature", "at temperature",
                 f"bin:temperature_{T}_k", f"temperature {T} K",
                 "Measurement", "Bin", prov, yr, doi)
            emit(mid, mtext, "has_value_bin", "has value bin",
                 bid, btext, "Measurement", "Bin", prov, yr, doi)
            emit(mid, mtext, "used_method", "used method",
                 "class:ml_predicted_heat_capacity", "ML-predicted heat capacity",
                 "Measurement", "Class", prov, yr, doi)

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


def harvest_core_mof() -> None:
    download()
    df = parse()
    assert len(df) > 0
    ent, rel = _write(df)
    print(f"[core_mof] triples={len(df):,}  entities={len(ent):,}  relations={len(rel)}"
          f"  year {100*df.year.notna().mean():.0f}%  doi {100*(df.doi != '').mean():.0f}%")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_core_mof()
