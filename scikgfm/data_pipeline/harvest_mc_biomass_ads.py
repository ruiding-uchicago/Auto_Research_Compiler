"""Phase 0 harvest — Materials Cloud Archive: biomass-upgrading impurity adsorption
(id="mc_biomass_ads").

Source
------
"High-throughput dataset of impurity adsorption on common catalysts in biomass
upgrading applications", Tacey, Kim, Vorotnikov et al. (NREL / Chemical Catalysis
for Bioenergy Consortium).

    Materials Cloud Archive record  mm9k2-h9a91
    https://archive.materialscloud.org/records/mm9k2-h9a91
    DOI (record)  10.24435/materialscloud:kr-m2
    published     2024-08-27   (this is the only version of the record)
    retrieved_at  2026-07-18

Download (the single 7.2 MB JSON; the 36 per-surface .tgz VASP archives, ~11 GB
total, are NOT needed and NOT downloaded):

    mkdir -p data/raw/mc_biomass_ads
    curl -L -o "data/raw/mc_biomass_ads/cpd_impurity_adsorption.json" \
      "https://archive.materialscloud.org/records/mm9k2-h9a91/files/CPD%20impurity%20adsorption%20dataset.json"

License
-------
CC-BY-4.0.  VERIFIED by reading the InvenioRDM record metadata served by the
Materials Cloud Archive REST API,

    GET https://archive.materialscloud.org/api/records/mm9k2-h9a91
    metadata.rights = [{"id": "cc-by-4.0",
                        "title": {"en": "Creative Commons Attribution 4.0 International"}}]

INDEPENDENT CAMPAIGN — evidence
-------------------------------
This is a single self-contained DFT campaign, not a re-publication of an
upstream table.  Every one of the 3,037 rows carries the *same* code and
settings block (`method`: VASP, plane-wave, PAW, PBE-D3 or PBE-D3+U, spin
polarised, no ZPE, unfixed substrate) and its own `emn_user` author record; the
record additionally ships the raw VASP output directory for every one of the 36
per-surface tarballs.  The systems are biomass-derived *impurities* (HCN, COS, K2O, HCl,
KCl, H2S, NH3, atomic Zn/Al/K/...) — a chemistry chosen for the Chemical
Catalysis for Bioenergy Consortium, absent from generic adsorption databases.

KG design
---------
The adsorption energy of an impurity depends jointly on the surface, the facet,
the site, the coverage and the DFT functional, so harvest conventions section 4 applies
in full: one reified adsorption event per row, conditions hung off the event.

    (surf)-[has_bulk_material]->(mat:<bulk>)
    (surf)-[has_facet]->(class:facet_<hkl>)
    (surf)-[has_surface_termination]->(class:termination_<x>)
    (surf)-[belongs_to_material_class]->(class:transition_metal|metal_oxide)
    (surf)-[has_space_group]->(class:spacegroup_<sym>)
    (surf)-[has_lattice_constant]->(bin:...)          quintile bins over 35 surfaces
    (mat)-[contains_element]->(elem:<sym>)

    (surf)-[has_adsorption_measurement]->(meas:ads_<n>)
    (meas)-[has_adsorbate]->(mol:<SMILES>)
    (meas)-[at_adsorption_site]->(class:site_<label>)
    (meas)-[at_surface_coverage]->(class:coverage_<a>_<b>)
    (meas)-[in_surface_supercell]->(class:supercell_<n>x<m>)
    (meas)-[used_method]->(class:method_vasp_pbe_d3[_u])
    (meas)-[has_adsorption_energy]->(bin:adsorption_energy_...)
    (meas)-[has_site_stability]->(class:most_stable_site|metastable_site)
    (meas)-[references_species]->(mol:<SMILES>)       energy reference state

TRAJECTORY POLICY (harvest conventions section 5)
------------------------------------------
Not applicable in the frame-by-frame sense: the JSON tabulates one *relaxed*
adsorption energy per (surface, adsorbate, site, coverage) configuration — the
relaxation trajectories only exist inside the per-surface .tgz VASP archives,
which we do not touch.  All 3,037 rows are distinct final states, so all are
kept; `is_most_stable_site` (927 True / 2,110 False) is preserved as a graph
edge rather than used as a filter, because the metastable sites are exactly the
site-selectivity signal this campaign was run to produce.

Binning
-------
  adsorption energy   PHYSICALLY MEANINGFUL eV ranges (weak physisorption
                      through strong chemisorption): 0 to -0.5, -0.5 to -1,
                      -1 to -2, -2 to -3, -3 to -5, < -5 eV
  lattice constant    QUINTILES over the 35 distinct surfaces (edges printed at
                      run time and embedded in the bin ids)

Run:
    python -m data_pipeline.harvest_mc_biomass_ads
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
RAW = os.path.join(DATA_ROOT, "raw", "mc_biomass_ads")
PROC = os.path.join(DATA_ROOT, "processed", "mc_biomass_ads")
SRC = os.path.join(RAW, "cpd_impurity_adsorption.json")

SOURCE_DOMAIN = "mc_biomass_ads"
DOI = "10.24435/materialscloud:kr-m2"
YEAR = "2024"


def _norm(s) -> str:
    """lowercase, strip, collapse whitespace to '_', drop id-illegal chars."""
    s = re.sub(r"\s+", "_", str(s).strip().lower())
    return re.sub(r"[^a-z0-9_.+/()\-]", "", s)


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _energy_bin(v):
    """Adsorption energy (eV, negative = bound). Physical adsorption-strength ranges."""
    if v is None:
        return None
    if v > -0.5:
        return "adsorption_energy_0_0p5_ev", "0 to -0.5 eV (weak/physisorbed)"
    if v > -1.0:
        return "adsorption_energy_0p5_1_ev", "-0.5 to -1 eV"
    if v > -2.0:
        return "adsorption_energy_1_2_ev", "-1 to -2 eV"
    if v > -3.0:
        return "adsorption_energy_2_3_ev", "-2 to -3 eV"
    if v > -5.0:
        return "adsorption_energy_3_5_ev", "-3 to -5 eV"
    return "adsorption_energy_5_inf_ev", "below -5 eV (very strong chemisorption)"


def _quintile_binner(vals, prop: str, unit_id: str, unit_txt: str, nd: int = 2):
    """value -> (bin_id, bin_text) using quintiles of the supplied population."""
    a = np.asarray([x for x in vals if x is not None], dtype=float)
    e = np.quantile(a, [0.2, 0.4, 0.6, 0.8])
    cuts = [float(a.min())] + [float(round(x, nd)) for x in e] + [float(a.max())]

    def fn(v):
        if v is None:
            return None
        k = int(np.searchsorted(e, v, side="right"))
        lo, hi = cuts[k], cuts[k + 1]
        return (f"{prop}_{lo}_{hi}_{unit_id}".replace("-", "m").replace(".", "p"),
                f"{lo}-{hi} {unit_txt}")

    return fn, cuts


_FORMULA_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")


def _bulk_name(bulk_material: dict) -> str:
    """The bulk formula, repairing one upstream data-entry typo.

    Exactly one of the 3,037 rows carries `name` == '`' (a stray backtick).  Its
    `bulk_surface_property_set` is otherwise byte-identical to the 151 Au(211)
    rows (same space group Fm3m, lattice constant 4.099 A, termination Au,
    1x3 cell) and its `elemental_formula` says Au, so the intended value is not
    in doubt.  Rather than special-casing that string we apply a general rule:
    if `name` is not a plausible formula token, rebuild it from the structured
    `elemental_formula` block, which is machine-generated and never corrupt.
    Without this the row would normalize to the empty id `mat:` and collide with
    any other malformed name.
    """
    name = str(bulk_material.get("name") or "").strip()
    if _FORMULA_RE.match(name):
        return name
    parts = []
    for k, v in sorted(bulk_material.items()):
        if not isinstance(v, dict):
            continue
        ef = v.get("elemental_formula") or {}
        sym = (ef.get("element") or {}).get("symbol")
        if not sym:
            continue
        c = ef.get("coefficient")
        parts.append((int(ef.get("sequence_num") or 0), str(sym),
                      "" if c in (1, None) else str(c)))
    rebuilt = "".join(s + c for _, s, c in sorted(parts))
    print(f"[repair] bulk name {name!r} is not a formula -> rebuilt as {rebuilt!r} "
          f"from elemental_formula")
    return rebuilt


def _elements(bulk_material: dict) -> list[str]:
    """Element symbols out of the nested `elemental_formula` blocks."""
    out = []
    for k, v in bulk_material.items():
        if not isinstance(v, dict):
            continue
        ef = v.get("elemental_formula") or {}
        sym = ((ef.get("element") or {}).get("symbol"))
        if sym:
            out.append(str(sym))
    return sorted(set(out))


def build_triples(recs: list) -> pd.DataFrame:
    rows: list[tuple] = []

    def emit(hid, htext, htype, rel, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rel, tid, htext, rtext, ttext, htype, ttype,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    # --- lattice-constant quintiles over the DISTINCT surfaces, not over rows
    # (rows are heavily unbalanced across surfaces; binning per row would let the
    # most-sampled surface dictate the edges) ---
    surf_lat: dict[str, float] = {}
    for r in recs:
        b = r["adsorption_measurement"]["bulk_surface_property_set"]
        key = f"{_bulk_name(b['bulk_surface_material'])}_{b['facet']['name']}"
        lat = _num((b.get("lattice_constant") or {}).get("lattice_constant_1"))
        if lat is not None:
            surf_lat.setdefault(key, lat)
    lat_fn, lat_cuts = _quintile_binner(list(surf_lat.values()),
                                        "lattice_constant", "a", "A")
    print(f"[bins] lattice constant quintile edges (over {len(surf_lat)} surfaces) = {lat_cuts}")

    seen_surface: set[str] = set()

    for n, r in enumerate(recs):
        m = r["adsorption_measurement"]
        b = m["bulk_surface_property_set"]

        bulk = _bulk_name(b["bulk_surface_material"])
        facet = str(b["facet"]["name"])                      # e.g. "(111)"
        facet_id = _norm(facet).strip("()")
        sid = f"surf:{_norm(bulk)}_{facet_id}"
        stext = f"{bulk}{facet} surface"
        prov = f"mc_biomass_ads#{n}"

        # ---- surface-level, functional-independent edges (emit once) ----
        if sid not in seen_surface:
            seen_surface.add(sid)
            mid_mat = f"mat:{_norm(bulk)}"
            emit(sid, stext, "Surface", "has_bulk_material", "has bulk material",
                 mid_mat, bulk, "Material", prov)
            for el in _elements(b["bulk_surface_material"]):
                emit(mid_mat, bulk, "Material", "contains_element", "contains element",
                     f"elem:{_norm(el)}", el, "Element", prov)
            emit(sid, stext, "Surface", "has_facet", "has facet",
                 f"class:facet_{facet_id}", facet, "Class", prov)
            term = b.get("termination")
            if term:
                emit(sid, stext, "Surface", "has_surface_termination",
                     "has surface termination", f"class:termination_{_norm(term)}",
                     str(term), "Class", prov)
            klass = (b.get("primary_bulk_class") or {}).get("name")
            if klass:
                emit(sid, stext, "Surface", "belongs_to_material_class",
                     "belongs to material class", f"class:{_norm(klass)}",
                     str(klass), "Class", prov)
            spg = b.get("space_group")
            if spg:
                emit(sid, stext, "Surface", "has_space_group", "has space group",
                     f"class:spacegroup_{_norm(spg)}", str(spg), "Class", prov)
            lb = lat_fn(surf_lat.get(f"{bulk}_{facet}"))
            if lb:
                emit(sid, stext, "Surface", "has_lattice_constant",
                     "has lattice constant", f"bin:{lb[0]}", lb[1], "Bin", prov)

        # ---- the reified adsorption event ----
        ev = f"meas:ads_{n:05d}"
        ads = m["adsorbate_species"]
        ads_name = str(ads.get("name") or ads.get("formula"))
        evtext = f"{ads_name} on {bulk}{facet} at site {m['adsorption_site']['site_name']}"
        emit(sid, stext, "Surface", "has_adsorption_measurement",
             "has adsorption measurement", ev, evtext, "Measurement", prov)

        # SMILES are case-SENSITIVE, so unlike every other id here they are not
        # lowercased -- '[Al]' and '[AL]' are not the same species.
        smi = str(ads.get("smiles") or "").strip()
        if smi and not re.search(r"\s", smi):
            emit(ev, evtext, "Measurement", "has_adsorbate", "has adsorbate",
                 f"mol:{smi}", ads_name, "Molecule", prov)

        site = str(m["adsorption_site"]["site_name"])
        emit(ev, evtext, "Measurement", "at_adsorption_site", "at adsorption site",
             f"class:site_{_norm(site)}", f"site {site}", "Class", prov)

        fr = (m.get("adsorbate_fraction") or {}).get("fraction")
        if fr:
            emit(ev, evtext, "Measurement", "at_surface_coverage", "at surface coverage",
                 f"class:coverage_{_norm(fr).replace('/', '_')}", f"{fr} ML", "Class", prov)

        cs = (b.get("cell_symmetry") or {}).get("name")
        if cs:
            emit(ev, evtext, "Measurement", "in_surface_supercell", "in surface supercell",
                 f"class:supercell_{_norm(cs)}", f"{cs} supercell", "Class", prov)

        meth = m.get("method") or {}
        xc = str(meth.get("exchange_correlation") or "")
        soft = str(meth.get("software") or "")
        if xc:
            label = f"{soft} {xc} plane-wave PAW"
            emit(ev, evtext, "Measurement", "used_method", "used method",
                 f"class:method_{_norm(soft)}_{_norm(xc)}", label, "Class", prov)

        eb = _energy_bin(_num(m.get("adsorption_energy")))
        if eb:
            emit(ev, evtext, "Measurement", "has_adsorption_energy",
                 "has adsorption energy", f"bin:{eb[0]}", eb[1], "Bin", prov)

        st = m.get("is_most_stable_site")
        if st is not None:
            lab = "most_stable_site" if bool(st) else "metastable_site"
            emit(ev, evtext, "Measurement", "has_site_stability", "has site stability",
                 f"class:{lab}", lab.replace("_", " "), "Class", prov)

        for ref in m.get("adsorption_reference_species_set") or []:
            sp = ref.get("species") or {}
            rsmi = str(sp.get("smiles") or "").strip()
            if rsmi and not re.search(r"\s", rsmi):
                emit(ev, evtext, "Measurement", "references_species", "references species",
                     f"mol:{rsmi}", str(sp.get("name") or sp.get("formula")),
                     "Molecule", prov)

    df = pd.DataFrame(rows, columns=COLUMNS + ["year", "doi"])
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    return df


def assert_ids_injective(df: pd.DataFrame) -> None:
    """No two DIFFERENT things may share an id (the silent-merge bug)."""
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


def harvest_mc_biomass_ads() -> dict:
    if not os.path.exists(SRC):
        raise SystemExit(f"missing {SRC} — see the download command in this file's docstring")
    with open(SRC) as fh:
        recs = json.load(fh)
    print(f"[load] {len(recs)} adsorption measurements")
    df = build_triples(recs)
    assert_ids_injective(df)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[mc_biomass_ads] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:32} {n}")
    return stats


if __name__ == "__main__":
    harvest_mc_biomass_ads()
