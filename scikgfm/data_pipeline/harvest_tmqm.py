"""Phase-0 harvester — tmQM transition-metal-complex KG (id="tmqm").

Source
------
tmQM, 2024 release — https://github.com/uiocompcat/tmQM  (MIT licence, see LICENSE
in that repo: "MIT License / Copyright (c) 2024 Bastian Bjerkem Skjelstad").
108,541 mononuclear transition-metal complexes (TMCs) extracted from the 2024
release of the Cambridge Structural Database, geometry-optimised at GFN2-xTB and
single-point-evaluated at DFT(TPSSh-D3BJ/def2-SVP).

Two raw files are used:

  tmQM/tmQM_y.csv     (~20 MB, plain CSV, ';'-separated)
      CSD_code; Electronic_E; Dispersion_E; Dipole_M; Metal_q; HL_Gap;
      HOMO_Energy; LUMO_Energy; Polarizability; CSD_years; SMILES
  tmQM/tmQM_X{1,2,3}.xyz.gz   (~68 MB each)
      XYZ geometries.  ONLY the per-molecule comment line is used, e.g.
        CSD_code = WELROW | q = 0 | S = 0 | Stoichiometry = C40H36LaN2P3Se6 | MND = 8 | 2020-2024 CSD
      which carries total charge (q), spin (S), stoichiometry and the metal node
      degree (MND = coordination number of the metal centre).

The three .xyz.gz payloads are ~204 MB and are NOT kept in the repo.  They are
downloaded, distilled into data/raw/tmqm/tmQM_meta.csv (3.8 MB) and then
deleted.  Exact download commands:

    curl -sL -o data/raw/tmqm/tmQM_y.csv \
      https://raw.githubusercontent.com/uiocompcat/tmQM/master/tmQM/tmQM_y.csv
    for i in 1 2 3; do curl -sL -o data/raw/tmqm/tmQM_X$i.xyz.gz \
      https://raw.githubusercontent.com/uiocompcat/tmQM/master/tmQM/tmQM_X$i.xyz.gz; done

Why this KG matters for SciKGFM
------------------------------
tmQM is our molecular-chemistry <-> inorganic-materials BRIDGE.  The design
therefore deliberately keeps the *structural* relations, not only the properties:

    (Molecule)-[contains_metal]->(Element)             the TM centre
    (Molecule)-[contains_element]->(Element)           every element in the formula
    (Molecule)-[has_metal_coordination]->(Class)       MND, coordination number
    (Molecule)-[has_spin_state]->(Class)               S
    (Molecule)-[has_total_charge]->(Class)             q
    (Molecule)-[in_metal_series]->(Class)              3d / 4d / 5d

`contains_element` / `contains_metal` share the SAME `elem:` namespace that
supercon, hea, hymarc, obelix and core_mof use, so a KGE model can walk from an
organometallic complex to an inorganic solid through the periodic table.

Binning
-------
All six continuous DFT/xTB properties are binned by **quintiles of this KG's own
distribution** (edges rounded to 2 s.f. and printed by the script).  Quintiles
rather than physical decades because HOMO/LUMO/gap/polarizability have no
canonical domain breakpoints.  Hartree quantities are converted to eV first so
the bin labels read in the unit chemists use.

Spin caveat (stated in the report, not hidden)
----------------------------------------------
tmQM 2024 is closed-shell-singlet by construction: S = 0 for all 108,541 entries.
`has_spin_state` therefore has a single tail node.  It is emitted because it is a
genuine field of the source and it declares the electronic state the properties
belong to — but it carries no discriminative signal and must not be read as one.

Provenance / year / doi
-----------------------
provenance = "tmqm#<CSD_code>".  The source has no per-complex year (only a CSD
release RANGE, '1965-2020' / '2020-2024') and no per-complex DOI, so `year` is
omitted entirely and `doi` is "" — neither is fabricated.

Run:
    python -m data_pipeline.harvest_tmqm
"""
from __future__ import annotations

import gzip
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

_KG = "tmqm"
_RAW_DIR = os.path.join(RAW, _KG)
_Y_CSV = os.path.join(_RAW_DIR, "tmQM_y.csv")
_META_CSV = os.path.join(_RAW_DIR, "tmQM_meta.csv")
_OUT_DIR = os.path.join(PROC, _KG)

_BASE = "https://raw.githubusercontent.com/uiocompcat/tmQM/master/tmQM/"

COLUMNS = ["head_id", "relation_id", "tail_id",
           "head_text", "relation_text", "tail_text",
           "head_type", "tail_type", "source_domain", "provenance", "doi"]

HARTREE_EV = 27.211386

# the 30 transition metals covered by tmQM (3d: Sc-Zn, 4d: Y-Cd, 5d: La, Hf-Hg)
SERIES = {
    "3d": ["Sc", "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn"],
    "4d": ["Y", "Zr", "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd"],
    "5d": ["La", "Hf", "Ta", "W", "Re", "Os", "Ir", "Pt", "Au", "Hg"],
}
METAL_SERIES = {m: s for s, ms in SERIES.items() for m in ms}
TM = set(METAL_SERIES)

_FORMULA_RE = re.compile(r"([A-Z][a-z]?)(\d*)")


# ---------------------------------------------------------------------------
# Download / distil
# ---------------------------------------------------------------------------

def _get(url: str, dest: str) -> None:
    if requests is None:
        raise RuntimeError(f"requests unavailable and {dest} not cached")
    r = requests.get(url, timeout=600)
    r.raise_for_status()
    with open(dest, "wb") as f:
        f.write(r.content)


def download() -> None:
    """Fetch tmQM_y.csv, and distil the three .xyz.gz into tmQM_meta.csv."""
    os.makedirs(_RAW_DIR, exist_ok=True)
    if not (os.path.exists(_Y_CSV) and os.path.getsize(_Y_CSV) > 1_000_000):
        _get(_BASE + "tmQM_y.csv", _Y_CSV)

    if os.path.exists(_META_CSV) and os.path.getsize(_META_CSV) > 100_000:
        return
    rows = []
    for i in (1, 2, 3):
        gz = os.path.join(_RAW_DIR, f"tmQM_X{i}.xyz.gz")
        if not os.path.exists(gz):
            _get(_BASE + f"tmQM_X{i}.xyz.gz", gz)
        with gzip.open(gz, "rt", errors="replace") as f:
            for line in f:
                if line.startswith("CSD_code"):
                    rows.append(dict(p.strip().split(" = ", 1)
                                     for p in line.strip().split(" | ") if " = " in p))
        os.remove(gz)  # 68 MB each; the distilled comment lines are all we need
    pd.DataFrame(rows).to_csv(_META_CSV, index=False)


# ---------------------------------------------------------------------------
# Binning: quintiles of this KG's own distribution
# ---------------------------------------------------------------------------

def _sig(x: float) -> str:
    """Short readable number for a bin label."""
    if x == 0:
        return "0"
    a = abs(x)
    d = 2 if a >= 10 else (3 if a >= 1 else 4)
    s = f"{x:.{d}g}"
    return s.replace("+", "").replace("e0", "e")


def quantile_bins(series: pd.Series, prop: str, unit: str, n: int = 5):
    """Return (labels, ids) aligned to `series`, using n quantile bins.

    Bin id  : bin:<prop>_<lo>_<hi>_<unit>   (unit slug, '.'/'-' kept out of ids)
    Bin text: '<lo>-<hi> <unit>'
    """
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
            ids.append(None)
            texts.append(None)
            continue
        i = int(i)
        lo, hi = lab_lo[i], lab_hi[i]
        # 'neg' keeps the sign, which a bare [^a-z0-9] squash would silently drop
        # and would collide bin:x_-0.29_-0.18 with bin:x_0.29_0.18
        sid = re.sub(r"[^a-z0-9]+", "_",
                     f"{lo}_{hi}".lower().replace("-", "neg")).strip("_")
        ids.append(f"bin:{prop}_{sid}_{uslug}")
        if lo == "min":
            texts.append(f"{pretty} below {hi} {unit}")
        elif hi == "max":
            texts.append(f"{pretty} above {lo} {unit}")
        else:
            texts.append(f"{pretty} {lo} to {hi} {unit}")
    return ids, texts


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

# (source column, transform, relation_id, relation_text, bin-property, unit)
_PROPS = [
    ("HL_Gap", HARTREE_EV, "has_homo_lumo_gap", "has homo lumo gap", "homo_lumo_gap", "eV"),
    ("HOMO_Energy", HARTREE_EV, "has_homo_energy", "has homo energy", "homo_energy", "eV"),
    ("LUMO_Energy", HARTREE_EV, "has_lumo_energy", "has lumo energy", "lumo_energy", "eV"),
    ("Metal_q", 1.0, "has_metal_natural_charge", "has metal natural charge",
     "metal_natural_charge", "e"),
    ("Dipole_M", 1.0, "has_dipole_moment", "has dipole moment", "dipole_moment", "D"),
    ("Polarizability", 1.0, "has_polarizability", "has polarizability",
     "polarizability", "au"),
]


def _elements(stoich: str) -> list[str]:
    out = []
    for sym, _ in _FORMULA_RE.findall(str(stoich)):
        if sym and sym not in out:
            out.append(sym)
    return out


def _charge_class(q):
    q = int(q)
    if q == 0:
        return "charge_neutral", "neutral (q = 0)"
    return (f"charge_plus_{q}", f"cation (q = +{q})") if q > 0 else \
           (f"charge_minus_{abs(q)}", f"anion (q = {q})")


def parse() -> pd.DataFrame:
    y = pd.read_csv(_Y_CSV, sep=";")
    m = pd.read_csv(_META_CSV)
    df = y.merge(m, on="CSD_code", how="inner")
    assert len(df) == len(y) == len(m), f"join lost rows: {len(df)}/{len(y)}/{len(m)}"

    # pre-compute bins for every continuous property
    binned = {}
    for col, scale, rid, rtext, prop, unit in _PROPS:
        ids, texts = quantile_bins(df[col] * scale, prop, unit)
        binned[rid] = (ids, texts, rtext)

    rows: list[tuple] = []

    def emit(hid, htext, rid, rtext, tid, ttext, htype, ttype, prov):
        rows.append((hid, rid, tid, htext, rtext, ttext, htype, ttype, _KG, prov, ""))

    codes = df["CSD_code"].astype(str).values
    stoich = df["Stoichiometry"].astype(str).values
    mnd = df["MND"].values
    spin = df["S"].values
    chg = df["q"].values

    for n in range(len(df)):
        code = codes[n]
        hid, htext = f"mol:{code.lower()}", code
        prov = f"tmqm#{code}"

        els = _elements(stoich[n])
        metals = [e for e in els if e in TM]
        for e in els:
            rel = ("contains_metal", "contains metal") if e in metals else \
                  ("contains_element", "contains element")
            emit(hid, htext, rel[0], rel[1], f"elem:{e.lower()}", e,
                 "Molecule", "Element", prov)
        for e in metals:
            s = METAL_SERIES[e]
            emit(hid, htext, "in_metal_series", "in metal series",
                 f"class:{s}_transition_metal", f"{s} transition metal",
                 "Molecule", "Class", prov)

        cn = int(mnd[n])
        emit(hid, htext, "has_metal_coordination", "has metal coordination",
             f"class:coordination_number_{cn}", f"coordination number {cn}",
             "Molecule", "Class", prov)

        s = int(spin[n])
        mult = 2 * s + 1
        name = {1: "singlet", 2: "doublet", 3: "triplet", 4: "quartet", 5: "quintet"}.get(
            mult, f"multiplicity {mult}")
        emit(hid, htext, "has_spin_state", "has spin state",
             f"class:spin_{name.replace(' ', '_')}", name, "Molecule", "Class", prov)

        cid, ctext = _charge_class(chg[n])
        emit(hid, htext, "has_total_charge", "has total charge",
             f"class:{cid}", ctext, "Molecule", "Class", prov)

        for rid, (ids, texts, rtext) in binned.items():
            if ids[n] is None:
                continue
            emit(hid, htext, rid, rtext, ids[n], texts[n], "Molecule", "Bin", prov)

    out = pd.DataFrame(rows, columns=COLUMNS)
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


def harvest_tmqm() -> None:
    download()
    df = parse()
    assert len(df) > 0
    ent, rel = _write(df)
    print(f"[tmqm] triples={len(df):,}  entities={len(ent):,}  relations={len(rel)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_tmqm()
