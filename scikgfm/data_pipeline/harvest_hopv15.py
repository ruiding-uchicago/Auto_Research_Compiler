"""Phase 0 harvest — Harvard Organic Photovoltaics 2015 (HOPV15) KG (id="hopv15").

Source
------
"The Harvard Organic Photovoltaics 2015 (HOPV) dataset: An experiment-theory
calibration resource." Lopez, Pyzer-Knapp, Simm, Lutzow, Li, Furedi, Sanders,
Oldenhof, Chang, Hopper, Amador-Bedolla, Aspuru-Guzik. *Sci. Data* 3, 160086 (2016).

    figshare article 1610063  (v4, published 2016-03-01)
    DOI: 10.6084/m9.figshare.1610063.v4
    file: HOPV_15_revised_2.data  (16.6 MB)
    download: https://ndownloader.figshare.com/files/4513735

License (READ from the figshare REST API, not assumed):
    GET https://api.figshare.com/v2/articles/1610063
    -> "license": {"value": 1, "name": "CC BY 4.0",
                   "url": "https://creativecommons.org/licenses/by/4.0/"}

Raw record format (flat text, one block per molecule):
    line 1  SMILES
    line 2  InChI
    line 3  doi, InChIKey, construction, architecture, acceptor,
            HOMO(eV), LUMO(eV), electrochemical gap(eV), optical gap(eV),
            PCE(%), Voc(V), Jsc(mA/cm2), FF(%)          <- EXPERIMENTAL
    line 4  SMILES (repeated)
    line 5  number of conformers
    then per conformer:
            "Conformer <k>" / n_atoms / n_atoms xyz lines /
            4 lines "QChem <functional>/def2-SVP DFT, HOMO, LUMO, gap, ..."  (Hartree)
    functionals: B3LYP, BP86, M06-2X, PBE0

CONFORMER HANDLING (cf. the harvest conventions 5)
---------------------------------------
The 350 molecules carry 4,855 conformers between them.  These are not a relaxation
trajectory, but emitting one triple per conformer would still manufacture ~14x
near-duplicate redundancy inside a single KG.  We therefore reduce to ONE value per
(molecule, functional, property) by taking the MEDIAN over that molecule's
conformers, and say so here and in the report.  Only HOMO / LUMO / gap are taken
from the DFT lines: the three trailing numbers on each line are not unambiguously
documented in the release, so they are left alone rather than guessed at.
Hartree are converted to eV (x 27.2114).

KG model — MEASUREMENT EVENTS ARE REIFIED
----------------------------------------
Both halves of this dataset are condition-dependent and must not be flattened into
relation ids.  A device PCE is only meaningful together with its acceptor and
architecture; a calculated HOMO is only meaningful together with its functional and
basis set.  So:

    mol:<InChIKey> --has_measurement-->          meas:hopv_<ik>_exp_pce
    meas:..._exp_pce --measures_property-->      class:power_conversion_efficiency
    meas:..._exp_pce --has_value_bin-->          bin:pce_3_4_pct
    meas:..._exp_pce --with_acceptor-->          mol:pc71bm
    meas:..._exp_pce --has_device_architecture-->class:bulk
    meas:..._exp_pce --has_data_origin-->        class:experimental

    mol:<InChIKey> --has_measurement-->          meas:hopv_<ik>_b3lyp_homo
    meas:..._b3lyp_homo --measures_property-->   class:homo_energy
    meas:..._b3lyp_homo --has_value_bin-->       bin:homo_neg5p5_neg5p2_ev
    meas:..._b3lyp_homo --computed_with_functional--> class:b3lyp
    meas:..._b3lyp_homo --used_basis_set-->      class:def2_svp
    meas:..._b3lyp_homo --has_data_origin-->     class:theoretical

Because experimental and theoretical values for the SAME property hang off the same
molecule node and differ only by their event's conditions, the experiment-theory
calibration that this dataset exists for survives the conversion intact.

Molecules are keyed by InChIKey (`mol:<inchikey>`), the same convention the
`nmrshiftdb` KG uses, so those nodes align across KGs.  The molecular formula is
parsed out of the InChI and emitted as a plain (unconditional) triple, again
matching `nmrshiftdb`'s `formula:` nodes.

Binning: physically meaningful frontier-orbital / photovoltaic brackets, not
quantiles (see _EDGES).

year: not carried per record in the .data file -> "" (never fabricated).
doi : the per-molecule reference DOI on line 3.

Run:
    python -m data_pipeline.harvest_hopv15
"""
from __future__ import annotations

import math
import os
import re
import statistics

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "hopv15")
PROC = os.path.join(DATA_ROOT, "processed", "hopv15")

_DATA = os.path.join(RAW, "HOPV_15_revised_2.data")
_DATA_URL = "https://ndownloader.figshare.com/files/4513735"

SOURCE_DOMAIN = "hopv15"
HARTREE_EV = 27.211386

# ---- experimental fields on line 3, in order after the 5 string fields -----
_EXP_FIELDS = [
    ("homo_energy", "ev", "eV"),
    ("lumo_energy", "ev", "eV"),
    ("electrochemical_gap", "ev", "eV"),
    ("optical_gap", "ev", "eV"),
    ("power_conversion_efficiency", "pct", "%"),
    ("open_circuit_voltage", "v", "V"),
    ("short_circuit_current_density", "ma_cm2", "mA/cm2"),
    ("fill_factor", "pct", "%"),
]

_EDGES: dict[str, list[float]] = {
    # frontier orbitals of donor polymers/small molecules (eV)
    "homo_energy": [-math.inf, -5.8, -5.5, -5.2, -5.0, -4.8, -4.5, math.inf],
    "lumo_energy": [-math.inf, -4.0, -3.7, -3.5, -3.3, -3.0, -2.5, math.inf],
    "electrochemical_gap": [0, 1.2, 1.5, 1.8, 2.0, 2.2, 2.5, 3.0, math.inf],
    "optical_gap": [0, 1.2, 1.5, 1.8, 2.0, 2.2, 2.5, 3.0, math.inf],
    "calculated_gap": [0, 1.2, 1.5, 1.8, 2.0, 2.2, 2.5, 3.0, math.inf],
    # device figures of merit
    "power_conversion_efficiency": [0, 1, 2, 3, 4, 5, 7, 10, math.inf],
    "open_circuit_voltage": [0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, math.inf],
    "short_circuit_current_density": [0, 2, 5, 8, 11, 14, 17, math.inf],
    "fill_factor": [0, 30, 40, 50, 55, 60, 65, 70, math.inf],
}

_UNITS = {
    "homo_energy": ("ev", "eV"),
    "lumo_energy": ("ev", "eV"),
    "electrochemical_gap": ("ev", "eV"),
    "optical_gap": ("ev", "eV"),
    "calculated_gap": ("ev", "eV"),
    "power_conversion_efficiency": ("pct", "%"),
    "open_circuit_voltage": ("v", "V"),
    "short_circuit_current_density": ("ma_cm2", "mA/cm2"),
    "fill_factor": ("pct", "%"),
}

_PROP_TEXT = {
    "homo_energy": "HOMO energy",
    "lumo_energy": "LUMO energy",
    "electrochemical_gap": "electrochemical gap",
    "optical_gap": "optical gap",
    "calculated_gap": "calculated HOMO-LUMO gap",
    "power_conversion_efficiency": "power conversion efficiency",
    "open_circuit_voltage": "open-circuit voltage",
    "short_circuit_current_density": "short-circuit current density",
    "fill_factor": "fill factor",
}

_PROP_SHORT = {
    "homo_energy": "homo",
    "lumo_energy": "lumo",
    "electrochemical_gap": "echemgap",
    "optical_gap": "optgap",
    "calculated_gap": "gap",
    "power_conversion_efficiency": "pce",
    "open_circuit_voltage": "voc",
    "short_circuit_current_density": "jsc",
    "fill_factor": "ff",
}


def _num_slug(x: float) -> str:
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "neginf"
    s = str(int(x)) if float(x).is_integer() else str(x)
    return s.replace(".", "p").replace("-", "neg")


def _num_txt(x: float) -> str:
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "-inf"
    return str(int(x)) if float(x).is_integer() else str(x)


def _bin(prop: str, v: float) -> tuple[str, str] | None:
    if v is None or math.isnan(v):
        return None
    unit, unit_txt = _UNITS[prop]
    edges = _EDGES[prop]
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= v < hi:
            return (f"bin:{prop}_{_num_slug(lo)}_{_num_slug(hi)}_{unit}",
                    f"{_num_txt(lo)} to {_num_txt(hi)} {unit_txt}")
    return None


_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slug(t: str) -> str:
    return _SLUG_RE.sub("_", t.strip().lower()).strip("_")


_INCHI_FORMULA_RE = re.compile(r"InChI=1S?/([^/\s]+)")


def _formula_from_inchi(inchi: str) -> str:
    m = _INCHI_FORMULA_RE.search(inchi)
    if not m:
        return ""
    f = m.group(1)
    return f if re.match(r"^[A-Za-z0-9.]+$", f) else ""


def _f(tok: str) -> float | None:
    tok = tok.strip()
    if not tok:
        return None
    try:
        v = float(tok)
    except ValueError:
        return None
    return None if math.isnan(v) else v


def _parse(path: str):
    """Yield one dict per molecule block."""
    with open(path, "r", errors="replace") as fh:
        lines = [ln.rstrip("\n") for ln in fh]
    i, n = 0, len(lines)
    while i < n:
        while i < n and not lines[i].strip():
            i += 1
        if i + 4 >= n:
            break
        smiles = lines[i].strip()
        inchi = lines[i + 1].strip()
        meta = [x.strip() for x in lines[i + 2].split(",")]
        i += 3
        i += 1                                   # repeated SMILES line
        try:
            n_conf = int(lines[i].strip())
        except ValueError:
            break
        i += 1

        # per-functional lists of (homo, lumo, gap) in Hartree, across conformers
        dft: dict[str, list[tuple[float, float, float]]] = {}
        for _ in range(n_conf):
            if i >= n or not lines[i].strip().lower().startswith("conformer"):
                break
            i += 1
            try:
                n_at = int(lines[i].strip())
            except (ValueError, IndexError):
                break
            i += 1 + n_at                        # skip the xyz block entirely
            while i < n and lines[i].lstrip().startswith("QChem"):
                parts = [p.strip() for p in lines[i].split(",")]
                m = re.match(r"QChem\s+(\S+?)/", parts[0])
                if m and len(parts) >= 4:
                    func = m.group(1)
                    h, l, g = _f(parts[1]), _f(parts[2]), _f(parts[3])
                    if None not in (h, l, g):
                        dft.setdefault(func, []).append((h, l, g))
                i += 1

        yield dict(smiles=smiles, inchi=inchi, meta=meta,
                   n_conf=n_conf, dft=dft)


def harvest_hopv15() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(_DATA):
        raise FileNotFoundError(
            f"Raw file missing at {_DATA}. Download once with:\n"
            f'  curl -sL "{_DATA_URL}" -o "{_DATA}"')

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

    n_mol = n_conf_total = n_meas = 0

    for rec in _parse(_DATA):
        meta = rec["meta"]
        if len(meta) < 6:
            continue
        doi_raw, inchikey = meta[0], meta[1]
        if not inchikey or not re.match(r"^[A-Z]{14}-[A-Z]{10}-[A-Z]$", inchikey):
            continue
        n_mol += 1
        n_conf_total += rec["n_conf"]

        m_id = f"mol:{_slug(inchikey)}"
        m_txt = inchikey
        prov = f"hopv15#{inchikey}"
        doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi_raw.strip(), flags=re.I)
        if doi.lower() in ("na", "n/a", "none", "-"):
            doi = ""

        # ---- unconditional molecular facts (plain triples) ------------------
        formula = _formula_from_inchi(rec["inchi"])
        if formula:
            emit(m_id, m_txt, "Molecule",
                 "has_molecular_formula", "has molecular formula",
                 f"formula:{_slug(formula)}", formula, "Formula", prov, doi)
        construction = meta[2] if len(meta) > 2 else ""
        if construction and construction.lower() not in ("na", "n/a", ""):
            emit(m_id, m_txt, "Molecule",
                 "has_construction_type", "has construction type",
                 f"class:{_slug(construction)}", construction, "Class", prov, doi)

        architecture = meta[3] if len(meta) > 3 else ""
        acceptor = meta[4] if len(meta) > 4 else ""

        # ---- EXPERIMENTAL device measurements -> reified events -------------
        for k, (prop, _u, _ut) in enumerate(_EXP_FIELDS):
            idx = 5 + k
            if idx >= len(meta):
                break
            v = _f(meta[idx])
            if v is None:
                continue
            b = _bin(prop, v)
            if not b:
                continue
            ev_id = f"meas:hopv_{_slug(inchikey)}_exp_{_PROP_SHORT[prop]}"
            ev_txt = f"experimental {_PROP_TEXT[prop]} of {inchikey}"
            n_meas += 1
            emit(m_id, m_txt, "Molecule", "has_measurement", "has measurement",
                 ev_id, ev_txt, "Measurement", prov, doi)
            emit(ev_id, ev_txt, "Measurement", "measures_property", "measures property",
                 f"class:{prop}", _PROP_TEXT[prop], "Class", prov, doi)
            emit(ev_id, ev_txt, "Measurement", "has_value_bin", "has value bin",
                 b[0], b[1], "Bin", prov, doi)
            emit(ev_id, ev_txt, "Measurement", "has_data_origin", "has data origin",
                 "class:experimental", "experimental", "Class", prov, doi)
            # device context belongs on the EVENT, not in the relation id
            if acceptor and acceptor.lower() not in ("na", "n/a", ""):
                emit(ev_id, ev_txt, "Measurement", "with_acceptor", "with acceptor",
                     f"mol:{_slug(acceptor)}", acceptor, "Molecule", prov, doi)
            if architecture and architecture.lower() not in ("na", "n/a", ""):
                emit(ev_id, ev_txt, "Measurement",
                     "has_device_architecture", "has device architecture",
                     f"class:{_slug(architecture)}", architecture, "Class", prov, doi)

        # ---- THEORETICAL values: median over conformers ---------------------
        for func, vals in sorted(rec["dft"].items()):
            if not vals:
                continue
            homo = statistics.median(v[0] for v in vals) * HARTREE_EV
            lumo = statistics.median(v[1] for v in vals) * HARTREE_EV
            gap = statistics.median(v[2] for v in vals) * HARTREE_EV
            fslug = _slug(func)
            for prop, val in (("homo_energy", homo),
                              ("lumo_energy", lumo),
                              ("calculated_gap", gap)):
                b = _bin(prop, val)
                if not b:
                    continue
                ev_id = f"meas:hopv_{_slug(inchikey)}_{fslug}_{_PROP_SHORT[prop]}"
                ev_txt = f"{func} {_PROP_TEXT[prop]} of {inchikey}"
                n_meas += 1
                emit(m_id, m_txt, "Molecule", "has_measurement", "has measurement",
                     ev_id, ev_txt, "Measurement", prov, doi)
                emit(ev_id, ev_txt, "Measurement",
                     "measures_property", "measures property",
                     f"class:{prop}", _PROP_TEXT[prop], "Class", prov, doi)
                emit(ev_id, ev_txt, "Measurement", "has_value_bin", "has value bin",
                     b[0], b[1], "Bin", prov, doi)
                emit(ev_id, ev_txt, "Measurement",
                     "computed_with_functional", "computed with functional",
                     f"class:{fslug}", func, "Class", prov, doi)
                emit(ev_id, ev_txt, "Measurement", "used_basis_set", "used basis set",
                     "class:def2_svp", "def2-SVP", "Class", prov, doi)
                emit(ev_id, ev_txt, "Measurement", "has_data_origin", "has data origin",
                     "class:theoretical", "theoretical", "Class", prov, doi)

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

    print(f"[hopv15] molecules={n_mol} conformers seen={n_conf_total} "
          f"(median-reduced) events={n_meas}")
    print(f"  triples={len(df)} entities={len(ent)} relations={len(rels)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_hopv15()
