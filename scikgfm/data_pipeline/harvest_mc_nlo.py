"""Phase 0 harvest — high-throughput nonlinear-optical (SHG) DFPT database
(id="mc_nlo").

Source
------
"Accelerating the discovery of high-performance nonlinear optical materials
using active learning and high-throughput screening", Trinquet, Evans,
Rignanese (UCLouvain, MODL).

    Materials Cloud Archive record  zn7cy-7cs67
    https://archive.materialscloud.org/records/zn7cy-7cs67
    DOI (record)   10.24435/materialscloud:wk-qm
    OPTIMADE alias 10.24435/materialscloud:1z-pd  ->
                   https://optimade.materialscloud.org/archive/1z-pd
    published      2025-07-28
    retrieved_at   2026-07-18
    preprint       arXiv:2504.01526

Download (3.3 MB; the CIF tarball and the chemiscope bundle are not needed):

    mkdir -p data/raw/mc_nlo
    curl -L "https://archive.materialscloud.org/records/zn7cy-7cs67/files/data.tar.gz" \
      | tar xz -C data/raw/mc_nlo --strip-components=1   # -> dataset.csv

License
-------
CC-BY-4.0.  VERIFIED from the Archive REST API record metadata,
    GET https://archive.materialscloud.org/api/records/zn7cy-7cs67
    metadata.rights = [{"id": "cc-by-4.0",
                        "title": {"en": "Creative Commons Attribution 4.0 International"}}]

INDEPENDENT CAMPAIGN — evidence, and what is / is not independent
-----------------------------------------------------------------
Independent: ALL optical numbers here were computed by the authors with ABINIT
density-functional PERTURBATION theory in one workflow — the full 3x3x3 static
second-harmonic-generation tensor d_ijk, the 3x3 electronic dielectric tensor,
and the derived Kurtz-Perry powder coefficient, refractive index and
birefringence, at LDA and (for 692 of 2,233 entries) again at the HSE
scissor-corrected level.  No public database tabulates SHG tensors; this
campaign produced them.

NOT independent: the input STRUCTURES were pulled from two upstream databases
(1,099 Materials Project, 1,134 Alexandria), and `src_bandgap` / `src_ehull` are
copied from those upstreams.  We keep that lineage explicit and queryable:
  * the upstream identifier stays in `provenance` (e.g. `mc_nlo#shg_1|src:mp-1222661`)
  * (mat)-[has_structure_source]->(class:source_database_...) is an edge
  * the upstream PBE gap is emitted as its OWN calculation event whose
    `used_method` is `source database PBE`, so it can never be confused with the
    LDA/HSE numbers this campaign computed.

KG design — reified calculation events (harvest conventions section 4)
---------------------------------------------------------------
Every optical observable here depends on the level of theory: LDA underestimates
the gap and consequently OVERestimates chi(2), and the HSE scissor correction
routinely halves d_KP (median LDA d_KP 2.60 vs HSE 2.86 pm/V on the 692-entry
overlap, with individual materials moving by >2x).  Baking the functional into
relation names would be exactly the anti-pattern the spec forbids, so:

    (mat)-[contains_element]->(elem:<sym>)
    (mat)-[has_space_group]->(class:spacegroup_<symbol>)
    (mat)-[has_point_group]->(class:point_group_<symbol>)
    (mat)-[has_crystal_system]->(class:crystal_system_<name>)   derived from spg number
    (mat)-[has_structure_source]->(class:source_database_<db>)  LINEAGE
    (mat)-[has_energy_above_hull]->(bin:...)                    upstream value

    (mat)-[has_calculation]->(meas:<id>_lda | _hse | _src)
    (meas)-[used_method]->(class:functional_...)
    (meas)-[has_shg_coefficient]->(bin:d_kp_...)          LDA / HSE only
    (meas)-[has_dominant_shg_component]->(class:shg_component_d<i><l>)  Voigt label
    (meas)-[has_refractive_index]->(bin:...)              LDA / HSE only
    (meas)-[has_birefringence]->(bin:...)                 LDA / HSE only
    (meas)-[has_dielectric_constant]->(bin:...)           LDA / HSE only
    (meas)-[has_fundamental_band_gap]->(bin:bandgap_...)
    (meas)-[has_direct_band_gap]->(bin:bandgap_...)       LDA / HSE only
    (meas)-[has_gap_directness]->(class:direct_gap|indirect_gap)

`has_dominant_shg_component` is the Voigt label (d11...d36) of the largest-
magnitude entry of the CONVENTIONAL, Neumann-symmetrised tensor
`d_ijk_conv_neum` — i.e. which tensor element carries the response, which is the
symmetry-level fact an NLO crystal is selected on.  Voigt second index:
11->1, 22->2, 33->3, 23/32->4, 13/31->5, 12/21->6.

Binning
-------
PHYSICALLY MEANINGFUL fixed edges throughout (this KG's whole point is
comparison against the standard NLO reference crystals, so quantile edges fitted
to this particular sample would be the wrong ruler):
  d_KP           0-0.1 / 0.1-0.5 / 0.5-2 / 2-5 / 5-10 / 10-20 / >20 pm/V
                 (KDP is ~0.39, LiNbO3 ~5.5, AgGaS2 ~13 pm/V)
  refractive n   <1.5 / 1.5-2 / 2-2.5 / 2.5-3 / 3-4 / >4
  birefringence  <0.01 / 0.01-0.05 / 0.05-0.1 / 0.1-0.2 / >0.2
                 (0.05-0.1 is the usual phase-matchability window)
  eps_inf        <4 / 4-8 / 8-15 / 15-30 / >30   (trace/3 of the tensor)
  band gap       0 / 0-1 / 1-2 / 2-3 / 3-5 / >5 eV
  e_above_hull   0 / 0-0.01 / 0.01-0.025 / 0.025-0.05 / >0.05 eV/atom
                 (0.025 eV/atom ~ kT at room temperature)

Trajectory data: none — DFPT single points on already-relaxed cells.

Run:
    python -m data_pipeline.harvest_mc_nlo
"""
from __future__ import annotations

import json
import os
import re

import numpy as np
import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "mc_nlo")
PROC = os.path.join(DATA_ROOT, "processed", "mc_nlo")
CSV = os.path.join(RAW, "dataset.csv")

SOURCE_DOMAIN = "mc_nlo"
DOI = "10.24435/materialscloud:wk-qm"
YEAR = "2025"

# Voigt second index for the (j,k) pair of d_ijk
_VOIGT = {(0, 0): 1, (1, 1): 2, (2, 2): 3,
          (1, 2): 4, (2, 1): 4, (0, 2): 5, (2, 0): 5, (0, 1): 6, (1, 0): 6}


def _norm(s) -> str:
    s = re.sub(r"\s+", "_", str(s).strip().lower())
    return re.sub(r"[^a-z0-9_.+/\-]", "", s)


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _jload(v):
    if not isinstance(v, str) or not v.strip():
        return None
    try:
        return json.loads(v)
    except (ValueError, TypeError):
        return None


def _fixed_bin(v, prop, edges, labels):
    """edges ascending; len(labels) == len(edges)+1."""
    if v is None:
        return None
    i = int(np.searchsorted(np.asarray(edges, dtype=float), v, side="right"))
    lo = "min" if i == 0 else str(edges[i - 1])
    hi = "inf" if i == len(edges) else str(edges[i])
    bid = f"{prop}_{lo}_{hi}".replace(".", "p").replace("-", "m")
    return bid, labels[i]


_DKP_EDGES = [0.1, 0.5, 2.0, 5.0, 10.0, 20.0]
_DKP_LABELS = ["<0.1 pm/V", "0.1-0.5 pm/V", "0.5-2 pm/V", "2-5 pm/V",
               "5-10 pm/V", "10-20 pm/V", ">20 pm/V"]
_N_EDGES = [1.5, 2.0, 2.5, 3.0, 4.0]
_N_LABELS = ["<1.5", "1.5-2", "2-2.5", "2.5-3", "3-4", ">4"]
_BIREF_EDGES = [0.01, 0.05, 0.1, 0.2]
_BIREF_LABELS = ["<0.01", "0.01-0.05", "0.05-0.1", "0.1-0.2", ">0.2"]
_EPS_EDGES = [4.0, 8.0, 15.0, 30.0]
_EPS_LABELS = ["<4", "4-8", "8-15", "15-30", ">30"]
_HULL_EDGES = [1e-9, 0.01, 0.025, 0.05]
_HULL_LABELS = ["0 (on hull)", "0-0.01 eV/atom", "0.01-0.025 eV/atom",
                "0.025-0.05 eV/atom", ">0.05 eV/atom"]


def _gap_bin(v):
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


def _crystal_system(spg_number):
    n = _num(spg_number)
    if n is None:
        return None
    n = int(n)
    for hi, name in [(2, "triclinic"), (15, "monoclinic"), (74, "orthorhombic"),
                     (142, "tetragonal"), (167, "trigonal"), (194, "hexagonal"),
                     (230, "cubic")]:
        if n <= hi:
            return name
    return None


def _elements_from_structure(cell) -> list[str]:
    """Element symbols out of the pymatgen Structure dict stored as JSON."""
    s = _jload(cell)
    if not isinstance(s, dict):
        return []
    out = set()
    for site in s.get("sites") or []:
        for sp in site.get("species") or []:
            el = sp.get("element")
            if el:
                out.add(str(el))
    return sorted(out)


def _dominant_component(cell):
    """Voigt label of the largest |d_ijk| in the conventional Neumann tensor."""
    t = _jload(cell)
    if t is None:
        return None
    a = np.asarray(t, dtype=float)
    if a.shape != (3, 3, 3) or not np.isfinite(a).any():
        return None
    idx = np.unravel_index(int(np.nanargmax(np.abs(a))), a.shape)
    if not np.isfinite(a[idx]) or abs(a[idx]) == 0.0:
        return None
    i, j, k = (int(x) for x in idx)
    return f"d{i + 1}{_VOIGT[(j, k)]}"


def _eps_scalar(cell):
    """Isotropic average (trace/3) of the 3x3 electronic dielectric tensor."""
    t = _jload(cell)
    if t is None:
        return None
    a = np.asarray(t, dtype=float)
    if a.shape != (3, 3) or not np.isfinite(a).all():
        return None
    return float(np.trace(a) / 3.0)


def build_triples(d: pd.DataFrame) -> pd.DataFrame:
    rows: list[tuple] = []

    def emit(hid, htext, htype, rel, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rel, tid, htext, rtext, ttext, htype, ttype,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    # LEVELS: (suffix, human label, d_KP col, n col, biref col, eps col,
    #          fundamental-gap col, direct-gap col, tensor col)
    LEVELS = [
        ("lda", "LDA DFPT (ABINIT)", "d_KP_conv_neum", "n", "biref", "eps_ij",
         "lda_bandgap_fund", "lda_bandgap_dir", "d_ijk_conv_neum"),
        ("hse", "HSE scissor-corrected DFPT (ABINIT)", "hse_d_KP_conv_neum",
         "hse_n", "hse_biref", "hse_eps_ij", "hse_bandgap_fund",
         "hse_bandgap_dir", "hse_d_ijk_conv_neum"),
    ]

    # NB: iterate as dicts. itertuples() would be fine here but iterrows()/dicts
    # is the house rule after dotted/odd column names bit us elsewhere.
    for rec in d.reset_index().to_dict("records"):
        row_id = str(rec["id"])                  # shg_0, shg_1, ...
        src_id = str(rec.get("src_id") or "").strip()
        src = str(rec.get("src") or "").strip()
        hid = f"mat:{_norm(row_id)}"
        elements = _elements_from_structure(rec.get("structure"))
        formula = "".join(elements) if elements else row_id
        htext = f"{formula} ({src_id})" if src_id else formula
        prov = f"mc_nlo#{row_id}" + (f"|src:{src_id}" if src_id else "")
        M = "Material"

        for el in elements:
            emit(hid, htext, M, "contains_element", "contains element",
                 f"elem:{_norm(el)}", el, "Element", prov)

        spg = rec.get("abi_spg_symbol")
        if isinstance(spg, str) and spg.strip():
            emit(hid, htext, M, "has_space_group", "has space group",
                 f"class:spacegroup_{_norm(spg)}", spg.strip(), "Class", prov)
        pg = rec.get("abi_pg_symbol")
        if isinstance(pg, str) and pg.strip():
            emit(hid, htext, M, "has_point_group", "has point group",
                 f"class:point_group_{_norm(pg)}", pg.strip(), "Class", prov)
        cs = _crystal_system(rec.get("abi_spg_number"))
        if cs:
            emit(hid, htext, M, "has_crystal_system", "has crystal system",
                 f"class:crystal_system_{cs}", cs, "Class", prov)
        if src:
            emit(hid, htext, M, "has_structure_source", "has structure source",
                 f"class:source_database_{_norm(src)}", src, "Class", prov)
        b = _fixed_bin(_num(rec.get("src_ehull")), "e_above_hull",
                       _HULL_EDGES, _HULL_LABELS)
        if b:
            emit(hid, htext, M, "has_energy_above_hull", "has energy above hull",
                 f"bin:{b[0]}", b[1], "Bin", prov)

        # ---- one calculation event per level of theory ----
        for suf, label, c_dkp, c_n, c_bi, c_eps, c_gf, c_gd, c_tensor in LEVELS:
            dkp = _num(rec.get(c_dkp))
            gf = _num(rec.get(c_gf))
            if dkp is None and gf is None:
                continue                       # this level was not run for this entry
            ev = f"meas:{_norm(row_id)}_{suf}"
            evtext = f"{htext} {label}"
            emit(hid, htext, M, "has_calculation", "has calculation",
                 ev, evtext, "Calculation", prov)
            emit(ev, evtext, "Calculation", "used_method", "used method",
                 f"class:functional_{_norm(label)}", label, "Class", prov)

            b = _fixed_bin(dkp, "d_kp", _DKP_EDGES, _DKP_LABELS)
            if b:
                emit(ev, evtext, "Calculation", "has_shg_coefficient",
                     "has shg coefficient", f"bin:{b[0]}", b[1], "Bin", prov)
            comp = _dominant_component(rec.get(c_tensor))
            if comp:
                emit(ev, evtext, "Calculation", "has_dominant_shg_component",
                     "has dominant shg component", f"class:shg_component_{comp}",
                     comp, "Class", prov)
            b = _fixed_bin(_num(rec.get(c_n)), "refractive_index", _N_EDGES, _N_LABELS)
            if b:
                emit(ev, evtext, "Calculation", "has_refractive_index",
                     "has refractive index", f"bin:{b[0]}", b[1], "Bin", prov)
            b = _fixed_bin(_num(rec.get(c_bi)), "birefringence", _BIREF_EDGES, _BIREF_LABELS)
            if b:
                emit(ev, evtext, "Calculation", "has_birefringence",
                     "has birefringence", f"bin:{b[0]}", b[1], "Bin", prov)
            b = _fixed_bin(_eps_scalar(rec.get(c_eps)), "dielectric_constant",
                           _EPS_EDGES, _EPS_LABELS)
            if b:
                emit(ev, evtext, "Calculation", "has_dielectric_constant",
                     "has dielectric constant", f"bin:{b[0]}", b[1], "Bin", prov)
            b = _gap_bin(gf)
            if b:
                emit(ev, evtext, "Calculation", "has_fundamental_band_gap",
                     "has fundamental band gap", f"bin:{b[0]}", b[1], "Bin", prov)
            gd = _num(rec.get(c_gd))
            b = _gap_bin(gd)
            if b:
                emit(ev, evtext, "Calculation", "has_direct_band_gap",
                     "has direct band gap", f"bin:{b[0]}", b[1], "Bin", prov)
            if gf is not None and gd is not None:
                lab = "direct_gap" if abs(gd - gf) < 1e-3 else "indirect_gap"
                emit(ev, evtext, "Calculation", "has_gap_directness",
                     "has gap directness", f"class:{lab}", lab.replace("_", " "),
                     "Class", prov)

        # ---- the UPSTREAM PBE gap, as its own event so it cannot be confused
        #      with anything this campaign computed ----
        sg = _num(rec.get("src_bandgap"))
        b = _gap_bin(sg)
        if b and src:
            ev = f"meas:{_norm(row_id)}_src"
            label = f"{src} PBE (upstream)"
            evtext = f"{htext} {label}"
            emit(hid, htext, M, "has_calculation", "has calculation",
                 ev, evtext, "Calculation", prov)
            emit(ev, evtext, "Calculation", "used_method", "used method",
                 f"class:functional_{_norm(label)}", label, "Class", prov)
            emit(ev, evtext, "Calculation", "has_fundamental_band_gap",
                 "has fundamental band gap", f"bin:{b[0]}", b[1], "Bin", prov)

    df = pd.DataFrame(rows, columns=COLUMNS + ["year", "doi"])
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    return df


def assert_ids_injective(df: pd.DataFrame) -> None:
    e = pd.concat([
        df[["head_id", "head_text", "head_type"]].rename(
            columns={"head_id": "id", "head_text": "text", "head_type": "type"}),
        df[["tail_id", "tail_text", "tail_type"]].rename(
            columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}),
    ], ignore_index=True).drop_duplicates()
    bad = e.groupby("id").size()
    bad = bad[bad > 1]
    if len(bad):
        ex = e[e.id.isin(bad.index[:5])].sort_values("id")
        raise AssertionError(f"{len(bad)} ids carry >1 (text,type) — silent merge:\n{ex}")
    print(f"[check] id injectivity ok ({len(e):,} entities, 1 (text,type) each)")


def harvest_mc_nlo() -> dict:
    if not os.path.exists(CSV):
        raise SystemExit(f"missing {CSV} — see the download command in this file's docstring")
    d = pd.read_csv(CSV, index_col=0, low_memory=False)
    d.index.name = "id"
    print(f"[load] {len(d)} SHG entries "
          f"({int(d['hse_d_KP_conv_neum'].notna().sum())} also at HSE level)")
    df = build_triples(d)
    assert_ids_injective(df)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[mc_nlo] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:32} {n}")
    return stats


if __name__ == "__main__":
    harvest_mc_nlo()
