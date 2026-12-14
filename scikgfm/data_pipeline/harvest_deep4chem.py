"""Phase 0 harvest — Deep4Chem dye/chromophore photophysics KG (id="deep4chem").

Source
------
"DB for chromophore" — the Deep4Chem experimental chromophore–solvent database
published with Joung, Han, Jeong & Park, *Sci. Data* 7, 295 (2020).

    figshare article 12045567  (v3, published 2024-10-21)
    DOI: 10.6084/m9.figshare.12045567.v3
    file: DB for chromophore_Sci_Data_rev03.csv  (3.2 MB)
    download: https://ndownloader.figshare.com/files/49887156

License (READ from the figshare REST API, not assumed):
    GET https://api.figshare.com/v2/articles/12045567
    -> "license": {"value": 1, "name": "CC BY 4.0",
                   "url": "https://creativecommons.org/licenses/by/4.0/"}
CC-BY-4.0 permits redistribution of derived data with attribution.

Raw layout (14 columns, 20,836 rows in v3):
    Tag, Chromophore (SMILES), Solvent (SMILES), Absorption max (nm),
    Emission max (nm), Lifetime (ns), Quantum yield, log(e/mol-1 dm3 cm-1),
    abs/emi FWHM (cm-1 and nm), Molecular weight (g mol-1), Reference (DOI)

KG model — MEASUREMENT EVENTS ARE REIFIED
----------------------------------------
Every photophysical observable in this database is solvent-conditioned: the same
chromophore absorbs/emits at different wavelengths in different solvents.  Baking
the solvent into the relation id (``has_absorption_max_in_toluene``) would explode
the relation vocabulary, so each (record, property) pair becomes a measurement
event node carrying its own conditions:

    mol:<chromophore SMILES>  --has_measurement-->   meas:d4c_<tag>_<prop>
    meas:d4c_<tag>_<prop>     --measures_property--> class:absorption_max
    meas:d4c_<tag>_<prop>     --in_solvent-->        mol:<solvent SMILES>
    meas:d4c_<tag>_<prop>     --has_value_bin-->     bin:absorption_max_400_450_nm

Molecular weight is a property of the molecule alone (not solvent-conditioned), so
it stays a plain triple:

    mol:<chromophore SMILES>  --has_molecular_weight_bin--> bin:molecular_weight_300_400_g_mol

Entity ids
----------
Molecules are keyed by their SMILES verbatim (``mol:N#Cc1cc2ccc(O)cc2oc1=O``).
SMILES is the source's own primary key, contains no whitespace, and is
case-significant (``c`` aromatic vs ``C`` aliphatic), so it is NOT lowercased —
lowercasing would merge chemically distinct structures.  This is deterministic
and reproducible, which is what the spec actually requires.

Binning
-------
Physically meaningful (not quantile) edges throughout — spectroscopic bands for
wavelengths, standard efficiency brackets for quantum yield, decades for lifetime
and molar absorptivity.  See _BINS below.  A derived Stokes shift
(emission max - absorption max) is emitted when both are present.

year: the CSV carries no year field -> "" (never fabricated).
doi : the "Reference" column is a literal DOI -> used as-is.

Run:
    python -m data_pipeline.harvest_deep4chem
"""
from __future__ import annotations

import math
import os
import re

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "deep4chem")
PROC = os.path.join(DATA_ROOT, "processed", "deep4chem")

_CSV = os.path.join(RAW, "deep4chem.csv")
_CSV_URL = "https://ndownloader.figshare.com/files/49887156"

SOURCE_DOMAIN = "deep4chem"

# ---------------------------------------------------------------------------
# Bin definitions: (property_id, unit_slug, unit_text, [edges], readable fmt)
# Edges are physically meaningful, NOT quantiles.
# ---------------------------------------------------------------------------
_BINS: dict[str, dict] = {
    # UV/vis absorption & emission bands
    "absorption_max": dict(
        unit="nm", unit_txt="nm",
        edges=[0, 200, 300, 350, 400, 450, 500, 550, 600, 700, math.inf]),
    "emission_max": dict(
        unit="nm", unit_txt="nm",
        edges=[0, 300, 350, 400, 450, 500, 550, 600, 700, 800, math.inf]),
    # Stokes shift (derived): emission max - absorption max
    "stokes_shift": dict(
        unit="nm", unit_txt="nm",
        edges=[-math.inf, 0, 20, 40, 60, 90, 130, 200, math.inf]),
    # fluorescence quantum yield, standard efficiency brackets (0-1)
    "quantum_yield": dict(
        unit="", unit_txt="",
        edges=[0, 0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 1.01]),
    # excited-state lifetime, decades
    "lifetime": dict(
        unit="ns", unit_txt="ns",
        edges=[0, 0.1, 0.5, 1, 3, 10, 30, 100, math.inf]),
    # log10 molar absorptivity
    "log_molar_absorptivity": dict(
        unit="log_m_1_cm_1", unit_txt="log(M-1 cm-1)",
        edges=[-math.inf, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, math.inf]),
    "molecular_weight": dict(
        unit="g_mol", unit_txt="g/mol",
        edges=[0, 200, 300, 400, 500, 700, 1000, math.inf]),
}

# CSV column -> property id
_PROP_COLS = {
    "Absorption max (nm)": "absorption_max",
    "Emission max (nm)": "emission_max",
    "Lifetime (ns)": "lifetime",
    "Quantum yield": "quantum_yield",
    "log(e/mol-1 dm3 cm-1)": "log_molar_absorptivity",
}

# short suffix for measurement-event ids
_PROP_SHORT = {
    "absorption_max": "absmax",
    "emission_max": "emimax",
    "stokes_shift": "stokes",
    "lifetime": "tau",
    "quantum_yield": "phi",
    "log_molar_absorptivity": "loge",
}

_PROP_TEXT = {
    "absorption_max": "absorption maximum",
    "emission_max": "emission maximum",
    "stokes_shift": "Stokes shift",
    "lifetime": "excited-state lifetime",
    "quantum_yield": "fluorescence quantum yield",
    "log_molar_absorptivity": "log molar absorptivity",
    "molecular_weight": "molecular weight",
}


def _num_slug(x: float) -> str:
    """Format a bin edge into an id-safe token."""
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "neginf"
    if float(x).is_integer():
        return str(int(x))
    return str(x).replace(".", "p").replace("-", "neg")


def _num_txt(x: float) -> str:
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "-inf"
    return str(int(x)) if float(x).is_integer() else str(x)


def _bin(prop: str, value: float) -> tuple[str, str] | None:
    """Return (bin_id, bin_text) for a raw value, or None if out of range/NaN."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    spec = _BINS[prop]
    edges = spec["edges"]
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= value < hi:
            unit = spec["unit"]
            bid = f"bin:{prop}_{_num_slug(lo)}_{_num_slug(hi)}"
            if unit:
                bid += f"_{unit}"
            txt = f"{_num_txt(lo)}-{_num_txt(hi)}"
            if spec["unit_txt"]:
                txt += f" {spec['unit_txt']}"
            return bid, txt
    return None


_WS = re.compile(r"\s+")


def _mol_id(smiles: str) -> str:
    """mol:<SMILES> — SMILES kept verbatim (case-significant), whitespace stripped."""
    return "mol:" + _WS.sub("_", smiles.strip())


def _clean_doi(v) -> str:
    if not isinstance(v, str):
        return ""
    v = v.strip()
    if not v or v.lower() in ("nan", "none", "n/a"):
        return ""
    v = re.sub(r"^https?://(dx\.)?doi\.org/", "", v, flags=re.I)
    return v


def harvest_deep4chem() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(_CSV):
        raise FileNotFoundError(
            f"Raw CSV missing at {_CSV}. Download once with:\n"
            f'  curl -sL "{_CSV_URL}" -o "{_CSV}"')

    df = pd.read_csv(_CSV)

    rows: list[dict] = []
    ent: dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov, doi):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=h_txt, relation_text=rtxt, tail_text=t_txt,
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov, year="", doi=doi))

    mw_done: set[str] = set()
    n_meas = 0

    for _, r in df.iterrows():
        chromo = r["Chromophore"]
        solv = r["Solvent"]
        if not isinstance(chromo, str) or not chromo.strip():
            continue
        tag = str(r["Tag"]).strip()
        prov = f"deep4chem#{tag}"
        doi = _clean_doi(r.get("Reference"))

        m_id = _mol_id(chromo)
        m_txt = chromo.strip()
        s_id = _mol_id(solv) if isinstance(solv, str) and solv.strip() else None
        s_txt = solv.strip() if s_id else None

        # ---- unconditional molecular property (plain triple) ----------------
        if m_id not in mw_done:
            b = _bin("molecular_weight", r.get("Molecular weight (g mol-1)"))
            if b:
                emit(m_id, m_txt, "Molecule",
                     "has_molecular_weight_bin", "has molecular weight bin",
                     b[0], b[1], "Bin", prov, doi)
                mw_done.add(m_id)

        # ---- solvent-conditioned observables -> reified measurement events ---
        vals: dict[str, float] = {}
        for col, prop in _PROP_COLS.items():
            v = r.get(col)
            if v is not None and not (isinstance(v, float) and math.isnan(v)):
                vals[prop] = float(v)
        # derived Stokes shift
        if "absorption_max" in vals and "emission_max" in vals:
            vals["stokes_shift"] = vals["emission_max"] - vals["absorption_max"]

        for prop, v in vals.items():
            b = _bin(prop, v)
            if not b:
                continue
            ev_id = f"meas:d4c_{tag}_{_PROP_SHORT[prop]}"
            ev_txt = f"{_PROP_TEXT[prop]} measurement (Deep4Chem record {tag})"
            n_meas += 1

            emit(m_id, m_txt, "Molecule",
                 "has_measurement", "has measurement",
                 ev_id, ev_txt, "Measurement", prov, doi)
            emit(ev_id, ev_txt, "Measurement",
                 "measures_property", "measures property",
                 f"class:{prop}", _PROP_TEXT[prop], "Class", prov, doi)
            emit(ev_id, ev_txt, "Measurement",
                 "has_value_bin", "has value bin",
                 b[0], b[1], "Bin", prov, doi)
            if s_id:
                emit(ev_id, ev_txt, "Measurement",
                     "in_solvent", "in solvent",
                     s_id, s_txt, "Molecule", prov, doi)

    df_out = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain",
        "provenance", "year", "doi"])
    df_out = df_out.drop_duplicates()
    assert len(df_out) > 0, "no triples built"
    df_out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)

    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()),
                 columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[deep4chem] records={len(df)} measurement events={n_meas}")
    print(f"  triples={len(df_out)} entities={len(ent)} relations={len(rels)}")
    print(df_out["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_deep4chem()
