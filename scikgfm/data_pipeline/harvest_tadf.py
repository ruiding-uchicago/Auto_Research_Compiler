"""Phase 0 harvest — TADF / OLED emitter photophysics KG (id="tadf").

Source
------
"A Database of Thermally Activated Delayed Fluorescent Molecules Auto-generated
from Scientific Literature with ChemDataExtractor" (Zhu, Cole et al.).

    figshare article 24004182  (v1, published 2023-12-19)
    DOI: 10.6084/m9.figshare.24004182.v1
    file: figshare_std_value_exp_flag.zip  (5.1 MB)
    download: https://ndownloader.figshare.com/files/43183206

License (READ from the figshare REST API, not assumed):
    GET https://api.figshare.com/v2/articles/24004182
    -> "license": {"value": 1, "name": "CC BY 4.0",
                   "url": "https://creativecommons.org/licenses/by/4.0/"}

Two CSVs ship in the zip:
    master_database.csv       25,482 records  (the headline database; no SMILES)
    subsidiary_database.csv    5,349 records  (a subset that DOES carry SMILES)
We harvest the master database and use the subsidiary purely as a
compound-name -> SMILES lookup, which lets us ground literature-mined names in
actual structures (and aligns those nodes with the `deep4chem` KG, which keys
molecules by SMILES the same way).

Four properties are recorded, all as ChemDataExtractor "models":
    EmissionWavelength            (nm)   photoluminescence peak
    PhotoluminescenceQuantumYield (%)    PLQY
    STSplit                       (eV)   singlet-triplet gap dE_ST
    DelayedLifetime               (us)   delayed-fluorescence lifetime

KG model — MEASUREMENT EVENTS ARE REIFIED
----------------------------------------
Every one of these observables depends on the measurement environment: the same
emitter has a different PLQY and emission peak in toluene solution vs. doped in a
mCP or PPT host film.  The host/phase therefore may NOT go into the relation id.
Each source record becomes a measurement event:

    mol:<name>        --has_measurement-->   meas:tadf_<row>
    meas:tadf_<row>   --measures_property--> class:emission_wavelength
    meas:tadf_<row>   --has_value_bin-->     bin:emission_wavelength_450_480_nm
    meas:tadf_<row>   --in_phase-->          class:film
    meas:tadf_<row>   --in_host_matrix-->    class:mcp
    meas:tadf_<row>   --has_data_origin-->   class:experimental
    mol:<name>        --has_canonical_structure--> mol:<SMILES>

Units in the raw file are dirty ("(us)", "[us]", "us(", "ms", "ns" ...).  The unit
token is extracted by regex and the value converted to a single canonical unit per
property before binning; records whose unit cannot be resolved are dropped rather
than guessed.

Binning
-------
Physically meaningful edges, not quantiles: emission wavelength on the standard
OLED colour bands (deep blue / blue / sky blue / green / yellow / orange / red),
dE_ST on the brackets that actually matter for reverse intersystem crossing
(<0.05 eV is the "ideal TADF" regime), PLQY on efficiency brackets, delayed
lifetime on decades.

year: parsed from metadata.date (the publication date of the mined paper).
doi : the source paper's DOI, as mined.

Run:
    python -m data_pipeline.harvest_tadf
"""
from __future__ import annotations

import json
import math
import os
import re

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "tadf")
PROC = os.path.join(DATA_ROOT, "processed", "tadf")

_DIR = os.path.join(RAW, "figshare_std_value_exp_flag")
_MASTER = os.path.join(_DIR, "master_database.csv")
_SUBSID = os.path.join(_DIR, "subsidiary_database.csv")
_ZIP_URL = "https://ndownloader.figshare.com/files/43183206"

SOURCE_DOMAIN = "tadf"

# model_name -> (property_id, canonical unit slug, canonical unit text)
_PROPS = {
    "EmissionWavelength": ("emission_wavelength", "nm", "nm"),
    "PhotoluminescenceQuantumYield": ("plqy", "pct", "%"),
    "STSplit": ("singlet_triplet_gap", "ev", "eV"),
    "DelayedLifetime": ("delayed_lifetime", "us", "us"),
}

_PROP_TEXT = {
    "emission_wavelength": "emission wavelength",
    "plqy": "photoluminescence quantum yield",
    "singlet_triplet_gap": "singlet-triplet energy gap",
    "delayed_lifetime": "delayed fluorescence lifetime",
}

_PROP_SHORT = {
    "emission_wavelength": "em",
    "plqy": "plqy",
    "singlet_triplet_gap": "dest",
    "delayed_lifetime": "taud",
}

# unit token -> multiplier into the canonical unit. Order matters (longest first).
_UNIT_FACTORS: dict[str, list[tuple[str, float]]] = {
    "emission_wavelength": [("nm", 1.0), ("um", 1000.0), ("μm", 1000.0)],
    "plqy": [("%", 1.0)],
    "singlet_triplet_gap": [("meV", 1e-3), ("eV", 1.0), ("cm-1", 1.2398e-4)],
    "delayed_lifetime": [("μs", 1.0), ("us", 1.0), ("ms", 1e3),
                         ("ns", 1e-3), ("ps", 1e-6), ("s", 1e6)],
}

# Physically meaningful bin edges in the canonical unit.
_EDGES: dict[str, list[float]] = {
    # OLED emission colour bands
    "emission_wavelength": [0, 400, 450, 480, 500, 530, 570, 600, 650, 750, math.inf],
    # PLQY efficiency brackets
    "plqy": [0, 10, 25, 50, 70, 85, 95, 100.01],
    # dE_ST: <0.05 eV is the regime where RISC is efficient
    "singlet_triplet_gap": [-math.inf, 0, 0.05, 0.10, 0.20, 0.30, 0.50, math.inf],
    # delayed lifetime, decades
    "delayed_lifetime": [0, 1, 3, 10, 30, 100, 1000, math.inf],
}


def _num_slug(x: float) -> str:
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "neginf"
    return str(int(x)) if float(x).is_integer() else str(x).replace(".", "p").replace("-", "neg")


def _num_txt(x: float) -> str:
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "-inf"
    return str(int(x)) if float(x).is_integer() else str(x)


def _bin(prop: str, v: float) -> tuple[str, str] | None:
    unit = _PROPS_BY_ID[prop][1]
    unit_txt = _PROPS_BY_ID[prop][2]
    edges = _EDGES[prop]
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= v < hi:
            return (f"bin:{prop}_{_num_slug(lo)}_{_num_slug(hi)}_{unit}",
                    f"{_num_txt(lo)}-{_num_txt(hi)} {unit_txt}")
    return None


_PROPS_BY_ID = {p: (p, u, ut) for (p, u, ut) in _PROPS.values()}

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slug(text: str) -> str:
    return _SLUG_RE.sub("_", text.strip().lower()).strip("_")


def _first_name(cell) -> str:
    """compound.names is a JSON list of strings; take the first usable one."""
    if not isinstance(cell, str) or not cell.strip():
        return ""
    try:
        names = json.loads(cell)
    except Exception:
        return ""
    if not isinstance(names, list):
        return ""
    for n in names:
        if isinstance(n, str):
            n = n.strip()
            # reject junk: empty, pure punctuation/number, absurdly long
            if 1 < len(n) <= 120 and re.search(r"[A-Za-z]", n):
                return n
    return ""


def _parse_value(cell) -> float | None:
    """standard_value is a JSON list like '[512.0]' (a range gives 2 values)."""
    if not isinstance(cell, str) or not cell.strip():
        return None
    try:
        v = json.loads(cell)
    except Exception:
        return None
    if isinstance(v, list) and v:
        nums = [float(x) for x in v if isinstance(x, (int, float))]
        if nums:
            return sum(nums) / len(nums)   # midpoint for reported ranges
    if isinstance(v, (int, float)):
        return float(v)
    return None


def _unit_factor(prop: str, raw_units) -> float | None:
    if not isinstance(raw_units, str):
        return None
    u = raw_units.strip()
    for token, factor in _UNIT_FACTORS[prop]:
        if token in u:
            # guard: 'ms'/'ns' also appear inside longer words; token match is
            # sufficient here because the candidate list is ordered longest-first
            return factor
    return None


_PHASE_MAP = {
    "film": "film", "films": "film", "thin film": "film", "thin films": "film",
    "thin-film": "film", "neat film": "film", "doped film": "film",
    "solution": "solution", "solutions": "solution", "solu": "solution",
    "powder": "powder", "crystal": "crystal", "host": "host_matrix",
    "hosts": "host_matrix", "gas": "gas", "toluene": "solution",
}


def _norm_phase(spec: str) -> str | None:
    s = spec.strip().lower()
    return _PHASE_MAP.get(s)


def _clean_doi(v) -> str:
    if not isinstance(v, str):
        return ""
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", v.strip(), flags=re.I)


def _year(v) -> str:
    if not isinstance(v, str):
        return ""
    m = re.match(r"(\d{4})", v.strip())
    return m.group(1) if m else ""


def harvest_tadf() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(_MASTER):
        raise FileNotFoundError(
            f"Raw CSVs missing at {_DIR}. Download+unzip once with:\n"
            f'  curl -sL "{_ZIP_URL}" -o {RAW}/tadf.zip && unzip -o {RAW}/tadf.zip -d {RAW}')

    master = pd.read_csv(_MASTER)
    subsid = pd.read_csv(_SUBSID)

    # name -> SMILES from the subsidiary database
    name2smiles: dict[str, str] = {}
    for _, r in subsid.iterrows():
        smi = r.get("compound.SMILES")
        if not isinstance(smi, str) or not smi.strip():
            continue
        cell = r.get("compound.names")
        if not isinstance(cell, str):
            continue
        try:
            names = json.loads(cell)
        except Exception:
            continue
        for n in names if isinstance(names, list) else []:
            if isinstance(n, str) and n.strip():
                name2smiles.setdefault(n.strip(), smi.strip())

    rows: list[dict] = []
    ent: dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov, year, doi):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=h_txt, relation_text=rtxt, tail_text=t_txt,
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov, year=year, doi=doi))

    n_meas = 0
    n_drop_unit = 0
    n_drop_name = 0
    struct_done: set[str] = set()

    for idx, r in master.iterrows():
        model = r.get("model_name")
        if model not in _PROPS:
            continue
        prop, _, _ = _PROPS[model]

        name = _first_name(r.get("compound.names"))
        if not name:
            n_drop_name += 1
            continue
        m_id = f"mol:{_slug(name)}"
        if m_id == "mol:":
            n_drop_name += 1
            continue

        val = _parse_value(r.get("standard_value"))
        if val is None:
            val = _parse_value(r.get("value"))
        if val is None:
            continue
        factor = _unit_factor(prop, r.get("raw_units"))
        if factor is None:
            n_drop_unit += 1
            continue
        b = _bin(prop, val * factor)
        if not b:
            continue

        prov = f"tadf#{idx}"
        year = _year(r.get("metadata.date"))
        doi = _clean_doi(r.get("doi"))

        ev_id = f"meas:tadf_{idx}_{_PROP_SHORT[prop]}"
        ev_txt = f"{_PROP_TEXT[prop]} measurement of {name} (TADF record {idx})"
        n_meas += 1

        emit(m_id, name, "Molecule", "has_measurement", "has measurement",
             ev_id, ev_txt, "Measurement", prov, year, doi)
        emit(ev_id, ev_txt, "Measurement", "measures_property", "measures property",
             f"class:{prop}", _PROP_TEXT[prop], "Class", prov, year, doi)
        emit(ev_id, ev_txt, "Measurement", "has_value_bin", "has value bin",
             b[0], b[1], "Bin", prov, year, doi)

        # ---- measurement conditions (NOT baked into the relation id) --------
        phase_cell = r.get("phase")
        if isinstance(phase_cell, str) and phase_cell.strip():
            try:
                ph = json.loads(phase_cell)
            except Exception:
                ph = {}
            if isinstance(ph, dict):
                spec = ph.get("specifier")
                if isinstance(spec, str):
                    p = _norm_phase(spec)
                    if p:
                        emit(ev_id, ev_txt, "Measurement", "in_phase", "in phase",
                             f"class:{p}", p.replace("_", " "), "Class", prov, year, doi)
                host = ph.get("host")
                if isinstance(host, str) and 0 < len(host.strip()) <= 60:
                    hs = _slug(host)
                    if hs:
                        emit(ev_id, ev_txt, "Measurement",
                             "in_host_matrix", "in host matrix",
                             f"class:{hs}", host.strip(), "Class", prov, year, doi)

        # ---- experimental vs theoretical provenance ------------------------
        flag = r.get("is_experimental")
        if flag == 1 or flag == 1.0:
            origin = "experimental"
        elif flag == 0 or flag == 0.0:
            origin = "theoretical"
        else:
            origin = None
        if origin:
            emit(ev_id, ev_txt, "Measurement", "has_data_origin", "has data origin",
                 f"class:{origin}", origin, "Class", prov, year, doi)

        # ---- structural grounding (aligns with deep4chem's mol:<SMILES>) ----
        smi = name2smiles.get(name)
        if smi and m_id not in struct_done:
            s_id = "mol:" + re.sub(r"\s+", "_", smi)
            if s_id != m_id:
                emit(m_id, name, "Molecule",
                     "has_canonical_structure", "has canonical structure",
                     s_id, smi, "Molecule", prov, year, doi)
                struct_done.add(m_id)

    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain",
        "provenance", "year", "doi"]).drop_duplicates()
    assert len(df) > 0, "no triples built"
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)

    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()),
                 columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[tadf] master rows={len(master)} events={n_meas} "
          f"(dropped: unresolvable unit={n_drop_unit}, no usable name={n_drop_name})")
    print(f"  triples={len(df)} entities={len(ent)} relations={len(rels)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_tadf()
