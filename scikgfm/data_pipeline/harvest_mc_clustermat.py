"""Phase 0 harvest — correlated-electron molecular-orbital (transition-metal
cluster) materials (id="mc_clustermat").

Source
------
"Discovery of correlated electron molecular orbital materials using graph
representations".

    Materials Cloud Archive record  j8qkt-5b883
    https://archive.materialscloud.org/records/j8qkt-5b883
    DOI (record)  10.24435/materialscloud:76-n2
    published     2026-01-12
    retrieved_at  2026-07-18

Download (~2.9 MB of CSV):

    mkdir -p data/raw/mc_clustermat
    for f in results_all_unfiltered_v3.csv \
             battery_compounds_with_electrode_data_v3.csv \
             cluster_materials_with_flatband_data_v3.csv README.txt ; do
      curl -L -o data/raw/mc_clustermat/$f \
        "https://archive.materialscloud.org/records/j8qkt-5b883/files/$f"
    done

License
-------
CC-BY-4.0.  VERIFIED from the Archive REST API record metadata,
    GET https://archive.materialscloud.org/api/records/j8qkt-5b883
    metadata.rights = [{"id": "cc-by-4.0",
                        "title": {"en": "Creative Commons Attribution 4.0 International"}}]

COUNTING DISCIPLINE — three files, ONE KG
------------------------------------------
The record ships three CSVs, and per the record's own README the two smaller
ones are strict SUBSETS of the master table joined on `material_id`
(battery: 1,590 rows / 470 with data; flat-band: 864 rows; 302 in both).  They
are not independent campaigns and are NOT counted as separate KGs — they are
merged here into one graph, with the extra columns attached as extra edges on
the same material nodes.  Splitting them would be exactly the "same archive,
different file" padding the brief forbids.

INDEPENDENT CAMPAIGN — evidence, and honest lineage
---------------------------------------------------
Independent: the CLUSTER DECOMPOSITION is this work's own analysis — a graph
algorithm run over each crystal to find transition-metal clusters and report,
per cluster, its size, its constituent elements, its point group, its average
intra-cluster bond length, whether it is shared between cells, and a derived
rank score.  Likewise the flat-band lattice analysis (which sublattice hosts the
flat band, how many flat bands, whether the flatness decays).  No upstream
database contains these.

NOT independent: `material_id` is a Materials Project id and the accompanying
bulk properties (`energy_above_hull`, `formation_energy_per_atom`, `band_gap`,
`total_magnetization`) and the electrode metrics (`average_voltage`,
`capacity_grav`, stability) are MP values, not recomputed here.  We keep this
visible: the MP id is the provenance string, `icsd_ids` become explicit `xref:`
nodes, and the electrode numbers live on a reified event whose `used_method` is
labelled as the Materials Project battery workflow.

NEW ID PREFIX (declared per harvest conventions section 2): `xref:` for a foreign-
database identifier, entity type `Xref` (same convention as mc_topoclass).

KG design
---------
    (mat)-[contains_element]->(elem:<sym>)
    (mat)-[in_chemical_system]->(class:chemical_system_<a-b>)
    (mat)-[has_space_group]->(class:spacegroup_<sym>)
    (mat)-[has_crystal_system]->(class:crystal_system_<name>)
    (mat)-[has_symmetry_property]->(class:polar|piezoelectric|enantiomorphic)
    (mat)-[has_icsd_id]->(xref:icsd-<n>)
    (mat)-[has_cluster_count]->(bin:...)
    (mat)-[has_predicted_dimensionality]->(class:dimensionality_0d..3d)
    (mat)-[cluster_contains_element]->(elem:<sym>)
    (mat)-[has_cluster_point_group]->(class:point_group_<pg>)
    (mat)-[has_cluster_size]->(bin:cluster_size_...)
    (mat)-[has_min_cluster_bond_length]->(bin:...)
    (mat)-[has_energy_above_hull|has_formation_energy|has_band_gap|
           has_total_magnetization]->(bin:...)

    (mat)-[has_electrode_performance]->(meas:<id>_electrode)   470 materials
    (meas)-[used_method]->(class:method_materials_project_battery_workflow)
    (meas)-[has_battery_type]->(class:battery_insertion)
    (meas)-[has_average_voltage|has_gravimetric_capacity|
            has_charged_stability|has_discharged_stability]->(bin:...)

    (mat)-[has_flat_band_sublattice]->(elem:<sym>)             864 materials
    (mat)-[has_flat_band_count]->(bin:...)
    (mat)-[has_flat_band_sublattice_size]->(bin:...)
    (mat)-[has_flat_band_lattice_dimensionality]->(class:...)
    (mat)-[has_flat_band_decay]->(class:flat_with_decay|flat_without_decay)

The electrode block is REIFIED (harvest conventions section 4) because voltage and
capacity are only defined relative to a working-ion/battery-type convention and
come from a different provenance than the cluster analysis; the flat-band and
cluster descriptors are unconditional properties of the crystal and stay as
plain edges.

Binning
-------
PHYSICALLY MEANINGFUL fixed edges where a standard scale exists:
  e_above_hull    0 / 0-0.025 / 0.025-0.1 / 0.1-0.5 / >0.5 eV/atom (0.025 ~ kT)
  band gap        0 (metal) / 0-1 / 1-2 / 2-3 / >3 eV
  magnetization   <1 / 1-3 / 3-5 / 5-8 / >=8 mu_B per cell
  average voltage <0 / 0-1 / 1-2 / 2-3 / 3-4 / >4 V (Li-ion cells sit at 3-4 V)
  capacity        <50 / 50-100 / 100-150 / 150-200 / 200-300 / >300 mAh/g
  stability       0-0.025 / 0.025-0.05 / 0.05-0.1 / >0.1 eV/atom
  cluster count   1 / 2 / 3-5 / >5      cluster size  2-4 / 5-8 / 9-16 / >16 atoms
  flat bands      1 / 2 / 3-4 / >4      FB sublattice sites  3 / 4 / 5-8 / 9-16 / >16
QUINTILES (no canonical scale; edges printed at run time and baked into the ids)
for formation energy per atom and minimum average intra-cluster bond length.

Trajectory data: none.

Run:
    python -m data_pipeline.harvest_mc_clustermat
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
RAW = os.path.join(DATA_ROOT, "raw", "mc_clustermat")
PROC = os.path.join(DATA_ROOT, "processed", "mc_clustermat")

MASTER = os.path.join(RAW, "results_all_unfiltered_v3.csv")
BATTERY = os.path.join(RAW, "battery_compounds_with_electrode_data_v3.csv")
FLATBAND = os.path.join(RAW, "cluster_materials_with_flatband_data_v3.csv")

SOURCE_DOMAIN = "mc_clustermat"
DOI = "10.24435/materialscloud:76-n2"
YEAR = "2026"

_ELEM_RE = re.compile(r"([A-Z][a-z]?)")
_CRYSTAL_RE = re.compile(r"CrystalSystem\.\w+:\s*'([^']+)'")


def _norm(s) -> str:
    s = re.sub(r"\s+", "_", str(s).strip().lower())
    return re.sub(r"[^a-z0-9_.+/\-]", "", s)


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _lit(v):
    """Parse a python-literal string cell ('[8]', "{'X0': 'Cs'}") safely."""
    if not isinstance(v, str) or not v.strip():
        return None
    try:
        return ast.literal_eval(v)
    except (ValueError, SyntaxError):
        return None


def _fixed_bin(v, prop, edges, labels):
    if v is None:
        return None
    i = int(np.searchsorted(np.asarray(edges, dtype=float), v, side="right"))
    lo = "min" if i == 0 else str(edges[i - 1])
    hi = "inf" if i == len(edges) else str(edges[i])
    return f"{prop}_{lo}_{hi}".replace(".", "p").replace("-", "m"), labels[i]


def _quintile_binner(vals, prop, unit_id, unit_txt, nd=2):
    a = np.asarray([x for x in vals if x is not None], dtype=float)
    e = np.quantile(a, [0.2, 0.4, 0.6, 0.8])
    cuts = [float(round(a.min(), nd))] + [float(round(x, nd)) for x in e] + \
           [float(round(a.max(), nd))]

    def fn(v):
        if v is None:
            return None
        k = int(np.searchsorted(e, v, side="right"))
        lo, hi = cuts[k], cuts[k + 1]
        return (f"{prop}_{lo}_{hi}_{unit_id}".replace("-", "m").replace(".", "p"),
                f"{lo}-{hi} {unit_txt}")

    return fn, cuts


_HULL = ([1e-9, 0.025, 0.1, 0.5],
         ["0 (on hull)", "0-0.025 eV/atom", "0.025-0.1 eV/atom",
          "0.1-0.5 eV/atom", ">0.5 eV/atom"])
_GAP = ([1e-6, 1.0, 2.0, 3.0],
        ["metallic (0 eV)", "0-1 eV", "1-2 eV", "2-3 eV", ">3 eV"])
_MAG = ([1.0, 3.0, 5.0, 8.0],
        ["<1 mu_B", "1-3 mu_B", "3-5 mu_B", "5-8 mu_B", ">=8 mu_B"])
_VOLT = ([0.0, 1.0, 2.0, 3.0, 4.0],
         ["<0 V", "0-1 V", "1-2 V", "2-3 V", "3-4 V", ">4 V"])
_CAP = ([50.0, 100.0, 150.0, 200.0, 300.0],
        ["<50 mAh/g", "50-100 mAh/g", "100-150 mAh/g", "150-200 mAh/g",
         "200-300 mAh/g", ">300 mAh/g"])
_STAB = ([0.025, 0.05, 0.1],
         ["0-0.025 eV/atom", "0.025-0.05 eV/atom", "0.05-0.1 eV/atom",
          ">0.1 eV/atom"])
_NCLUST = ([1, 2, 5], ["1 cluster", "2 clusters", "3-5 clusters", ">5 clusters"])
_CSIZE = ([4, 8, 16], ["2-4 atoms", "5-8 atoms", "9-16 atoms", ">16 atoms"])
_NFB = ([1, 2, 4], ["1 flat band", "2 flat bands", "3-4 flat bands", ">4 flat bands"])
_FBSITES = ([3, 4, 8, 16], ["3 sites", "4 sites", "5-8 sites", "9-16 sites", ">16 sites"])


def build_triples(master: pd.DataFrame, batt: pd.DataFrame,
                  fb: pd.DataFrame) -> pd.DataFrame:
    rows: list[tuple] = []

    def emit(hid, htext, htype, rel, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rel, tid, htext, rtext, ttext, htype, ttype,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    fe_fn, fe_cuts = _quintile_binner([_num(v) for v in master["formation_energy_per_atom"]],
                                      "formation_energy", "ev_atom", "eV/atom")
    bl_fn, bl_cuts = _quintile_binner([_num(v) for v in master["min_avg_distance"]],
                                      "cluster_bond_length", "a", "A")
    print(f"[bins] formation energy quintile edges = {fe_cuts}")
    print(f"[bins] cluster bond length quintile edges = {bl_cuts}")

    batt_by_id = {str(r["material_id"]): r for r in batt.to_dict("records")}
    fb_by_id = {str(r["material_id"]): r for r in fb.to_dict("records")}

    for rec in master.to_dict("records"):
        mid = str(rec["material_id"])
        hid = f"mat:{_norm(mid)}"
        formula = str(rec.get("formula") or mid)
        htext = f"{formula} ({mid})"
        prov = f"mc_clustermat#{mid}"
        M = "Material"

        for el in sorted(set(_ELEM_RE.findall(formula))):
            emit(hid, htext, M, "contains_element", "contains element",
                 f"elem:{_norm(el)}", el, "Element", prov)

        sysname = rec.get("compound_system")
        if isinstance(sysname, str) and sysname.strip():
            emit(hid, htext, M, "in_chemical_system", "in chemical system",
                 f"class:chemical_system_{_norm(sysname)}", sysname.strip(),
                 "Class", prov)

        spg = rec.get("space_group")
        if isinstance(spg, str) and spg.strip():
            emit(hid, htext, M, "has_space_group", "has space group",
                 f"class:spacegroup_{_norm(spg)}", spg.strip(), "Class", prov)

        m = _CRYSTAL_RE.search(str(rec.get("symmetry") or ""))
        if m:
            cs = m.group(1)
            emit(hid, htext, M, "has_crystal_system", "has crystal system",
                 f"class:crystal_system_{_norm(cs)}", cs, "Class", prov)

        for col, lab in [("Polar", "polar"), ("Piezoelectric", "piezoelectric"),
                         ("Enantiomorphic", "enantiomorphic")]:
            if str(rec.get(col)).strip().upper() == "Y":
                emit(hid, htext, M, "has_symmetry_property", "has symmetry property",
                     f"class:{lab}", lab, "Class", prov)

        dim = rec.get("predicted_dimentionality")     # sic: upstream column typo
        if isinstance(dim, str) and dim.strip():
            emit(hid, htext, M, "has_predicted_dimensionality",
                 "has predicted dimensionality",
                 f"class:dimensionality_{_norm(dim)}", dim.strip(), "Class", prov)

        for icsd in (_lit(rec.get("icsd_ids")) or []):
            icsd = str(icsd).strip()
            if icsd:
                emit(hid, htext, M, "has_icsd_id", "has icsd id",
                     f"xref:{_norm(icsd)}", icsd, "Xref", prov)

        # ---- cluster decomposition (this record's own analysis) ----
        cl_els = _lit(rec.get("cluster_elements")) or []
        flat = sorted({str(x) for grp in cl_els if isinstance(grp, list) for x in grp})
        for el in flat:
            emit(hid, htext, M, "cluster_contains_element", "cluster contains element",
                 f"elem:{_norm(el)}", el, "Element", prov)
        pgs = _lit(rec.get("point_groups")) or {}
        for pg in sorted({str(v) for v in (pgs.values() if isinstance(pgs, dict) else [])}):
            emit(hid, htext, M, "has_cluster_point_group", "has cluster point group",
                 f"class:point_group_{_norm(pg)}", pg, "Class", prov)
        for sz in sorted({int(x) for x in (_lit(rec.get("cluster_sizes")) or [])
                          if isinstance(x, (int, float))}):
            b = _fixed_bin(sz, "cluster_size", *_CSIZE)
            if b:
                emit(hid, htext, M, "has_cluster_size", "has cluster size",
                     f"bin:{b[0]}", b[1], "Bin", prov)
        b = _fixed_bin(_num(rec.get("num_clusters")), "cluster_count", *_NCLUST)
        if b:
            emit(hid, htext, M, "has_cluster_count", "has cluster count",
                 f"bin:{b[0]}", b[1], "Bin", prov)
        b = bl_fn(_num(rec.get("min_avg_distance")))
        if b:
            emit(hid, htext, M, "has_min_cluster_bond_length",
                 "has min cluster bond length", f"bin:{b[0]}", b[1], "Bin", prov)

        # ---- inherited Materials Project bulk properties ----
        for col, rel, rtext, spec in [
            ("energy_above_hull", "has_energy_above_hull", "has energy above hull", _HULL),
            ("band_gap", "has_band_gap", "has band gap", _GAP),
            ("total_magnetization", "has_total_magnetization", "has total magnetization", _MAG),
        ]:
            b = _fixed_bin(_num(rec.get(col)), col, *spec)
            if b:
                emit(hid, htext, M, rel, rtext, f"bin:{b[0]}", b[1], "Bin", prov)
        b = fe_fn(_num(rec.get("formation_energy_per_atom")))
        if b:
            emit(hid, htext, M, "has_formation_energy", "has formation energy",
                 f"bin:{b[0]}", b[1], "Bin", prov)

        # ---- reified electrode event (only where MP battery data exists) ----
        br = batt_by_id.get(mid)
        if br is not None and _num(br.get("average_voltage")) is not None:
            ev = f"meas:{_norm(mid)}_electrode"
            evtext = f"{htext} electrode performance"
            emit(hid, htext, M, "has_electrode_performance",
                 "has electrode performance", ev, evtext, "Measurement", prov)
            emit(ev, evtext, "Measurement", "used_method", "used method",
                 "class:method_materials_project_battery_workflow",
                 "Materials Project battery workflow", "Class", prov)
            bt = br.get("battery_type")
            if isinstance(bt, str) and bt.strip():
                emit(ev, evtext, "Measurement", "has_battery_type", "has battery type",
                     f"class:battery_{_norm(bt)}", f"{bt.strip()} battery", "Class", prov)
            for col, rel, rtext, spec in [
                ("average_voltage", "has_average_voltage", "has average voltage", _VOLT),
                ("capacity_grav", "has_gravimetric_capacity",
                 "has gravimetric capacity", _CAP),
                ("stability_charge", "has_charged_stability",
                 "has charged stability", _STAB),
                ("stability_discharge", "has_discharged_stability",
                 "has discharged stability", _STAB),
            ]:
                b = _fixed_bin(_num(br.get(col)), col, *spec)
                if b:
                    emit(ev, evtext, "Measurement", rel, rtext, f"bin:{b[0]}", b[1],
                         "Bin", prov)

        # ---- flat-band lattice analysis ----
        fr = fb_by_id.get(mid)
        if fr is not None:
            sub = fr.get("FB Sublattice")
            if isinstance(sub, str) and sub.strip():
                emit(hid, htext, M, "has_flat_band_sublattice",
                     "has flat band sublattice", f"elem:{_norm(sub)}", sub.strip(),
                     "Element", prov)
            b = _fixed_bin(_num(fr.get("N FBs")), "flat_band_count", *_NFB)
            if b:
                emit(hid, htext, M, "has_flat_band_count", "has flat band count",
                     f"bin:{b[0]}", b[1], "Bin", prov)
            b = _fixed_bin(_num(fr.get("Sites in FB Sublattice")),
                           "flat_band_sublattice_size", *_FBSITES)
            if b:
                emit(hid, htext, M, "has_flat_band_sublattice_size",
                     "has flat band sublattice size", f"bin:{b[0]}", b[1], "Bin", prov)
            dims = _lit(fr.get("FB Lattice Dimensionality")) or []
            for dv in sorted({int(x) for x in dims if isinstance(x, (int, float))}):
                emit(hid, htext, M, "has_flat_band_lattice_dimensionality",
                     "has flat band lattice dimensionality",
                     f"class:flat_band_dimensionality_{dv}d", f"{dv}D flat-band lattice",
                     "Class", prov)
            dec = fr.get("Flat with decay")
            if dec is not None and str(dec).strip() != "" and str(dec) != "nan":
                lab = "flat_with_decay" if str(dec).strip().lower() in ("true", "1") \
                    else "flat_without_decay"
                emit(hid, htext, M, "has_flat_band_decay", "has flat band decay",
                     f"class:{lab}", lab.replace("_", " "), "Class", prov)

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


def harvest_mc_clustermat() -> dict:
    for p in (MASTER, BATTERY, FLATBAND):
        if not os.path.exists(p):
            raise SystemExit(f"missing {p} — see the download command in this file's docstring")
    master = pd.read_csv(MASTER, low_memory=False)
    batt = pd.read_csv(BATTERY, low_memory=False)
    fb = pd.read_csv(FLATBAND, low_memory=False)
    assert master.material_id.duplicated().sum() == 0, "duplicate material_id in master table"
    print(f"[load] {len(master)} materials · {len(batt)} battery rows · {len(fb)} flat-band rows")
    df = build_triples(master, batt, fb)
    assert_ids_injective(df)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[mc_clustermat] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:40} {n}")
    return stats


if __name__ == "__main__":
    harvest_mc_clustermat()
