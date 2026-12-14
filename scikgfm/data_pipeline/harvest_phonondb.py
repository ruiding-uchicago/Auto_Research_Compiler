"""Phase 0 harvest — ab-initio phonon databases (id="phonondb").

This KG is the UNION of the two openly-licensed first-principles phonon
databases that actually exist in redistributable form.  Both are keyed by
Materials Project ids, so they share one entity space and merge cleanly; each
edge records which of the two it came from via `source_domain` + `provenance`.

  A) PhononDB @ MDR/NIMS  (Atsushi Togo)          source_domain="phonondb_mdr"
     Harmonic phonon calculations for 10,034 materials, plus lattice thermal
     conductivity (phono3py) for 4,811 of them.
     Manifest: https://github.com/atztogo/phonondb  ->  mdr/phonondb/README.md
                                                        mdr/phonondb_LTC/README.md
     Records:  https://mdr.nims.go.jp/concern/datasets/<id>
     Method:   VASP + phonopy finite displacement, PBEsol.

  B) Petretto et al. parsed phonon data           source_domain="phonondb_petretto"
     DFPT phonon band structures, DOS, and harmonic thermodynamics for 1,521
     semiconductors/insulators.
     figshare 10.6084/m9.figshare.5649298.v1 -> phonon/mp-<id>.json
     Method:   ABINIT DFPT (density-functional perturbation theory), PBE.

WHY BOTH — and why PhononDB alone was not enough
------------------------------------------------
The original site http://phonondb.mtl.kyoto-u.ac.jp/ is DEAD (the host no
longer resolves in DNS).  atztogo/phonondb's README states verbatim:

    "Original phonondb@kyoto-u website http://phonondb.mtl.kyoto-u.ac.jp/ was
     closed. The phonondb data have been migrated to data repository services,
     which are summarized below along with URL links to the phonondb data."

The migrated MDR data is published ONLY as one ZIP per material containing
`phonopy_params.yaml.xz` (force constants) plus PNG plots.  There is NO
tabulated form of any phonon observable: extracting a max frequency or an
imaginary-mode flag would require downloading 10,034 archives (~1 GB) and then
running phonopy to diagonalise every dynamical matrix.  That is a
recomputation, not a harvest, so we do NOT do it.

From MDR we therefore take the machine-readable MANIFEST (material, formula,
space-group symbol + number, which calculation types exist) — all real,
verifiable facts — and we take the actual phonon OBSERVABLES from Petretto,
which ships them pre-derived.  This is stated plainly rather than papering
over the gap.

LICENSES (both verified by reading the source, both redistributable)
--------------------------------------------------------------------
  A) MDR/NIMS records carry, in the record HTML, verbatim:
        "Creative Commons BY Attribution 4.0 International"
     with the deed link https://creativecommons.org/licenses/by/4.0/
     (checked on records m039k924j, 6w924j10f, n009w648s).
     CAVEAT recorded for the audit: the license is stated on the MDR record
     pages, NOT in the GitHub manifest repo (which has license: null), and the
     MDR DOI field is EMPTY on every record sampled -- so there is no
     per-dataset DOI to cite, only the record URL and Togo's papers.

  B) Petretto figshare API `license` field, verbatim:
        {"value": 2, "name": "CC0",
         "url": "https://creativecommons.org/publicdomain/zero/1.0/"}

The union therefore ships under the stricter of the two, CC-BY-4.0.

Downloads (run once; payloads are NOT committed)
------------------------------------------------
    mkdir -p data/raw/phonondb
    B="https://raw.githubusercontent.com/atztogo/phonondb/main/mdr"
    curl -L -o data/raw/phonondb/mdr_phonondb_README.md      "$B/phonondb/README.md"
    curl -L -o data/raw/phonondb/mdr_phonondb_LTC_README.md  "$B/phonondb_LTC/README.md"
    curl -L -o data/raw/phonondb/petretto_phonon.tar.bz2 \
        "https://ndownloader.figshare.com/files/9850858"
    tar xjf data/raw/phonondb/petretto_phonon.tar.bz2 -C data/raw/phonondb

KG design
---------
Material-level:
    (mat)-[contains_element]->(elem:<sym>)
    (mat)-[has_space_group]->(class:spacegroup_<symbol>)
    (mat)-[has_crystal_system]->(class:crystal_system_<sys>)   from SG number
    (mat)-[has_point_group]->(class:point_group_<pg>)          Petretto
    (mat)-[has_dynamical_stability]->(class:...)               Petretto flags
    (mat)-[has_max_phonon_frequency]->(bin:...)                Petretto
    (mat)-[has_dielectric_constant]->(bin:...)                 Petretto
    (mat)-[has_acoustic_sum_rule_breaking]->(bin:...)          Petretto

REIFIED CALCULATION EVENTS (spec section 4) -- two independent reasons here:
  1. the same material is computed by two different methods (finite
     displacement/PBEsol vs DFPT/PBE), and
  2. the thermodynamic quantities are TEMPERATURE-DEPENDENT.
So neither the method nor the temperature is baked into a relation id:

    (mat)-[has_calculation]->(meas:<mp>_<tag>)
    (meas)-[used_method]->(class:method_<...>)
    (meas)-[computes_property]->(class:harmonic_phonons | lattice_thermal_conductivity)

    (mat)-[has_measurement]->(meas:<mp>_thermo_<T>k)
    (meas)-[measures_property]->(class:harmonic_thermodynamics)
    (meas)-[at_temperature_bin]->(bin:temperature_<lo>_<hi>_k)
    (meas)-[has_heat_capacity]->(bin:heat_capacity_..._j_k_mol_atom)
    (meas)-[has_entropy]->(bin:entropy_..._j_k_mol)
    (meas)-[used_method]->(class:method_dfpt_abinit_pbe)

Binning
-------
  heat capacity   PHYSICAL: 0-5 / 5-10 / 10-15 / 15-20 / 20-25 J/K/mol-atom,
                  i.e. fractions of the Dulong-Petit limit 3R = 24.94.
  max frequency   PHYSICAL cm^-1 ranges (200/400/600/1000/2000 boundaries).
  ASR breaking    DECADES in cm^-1 (a numerical-quality metric).
  dielectric      PHYSICAL ranges (5/10/20/50).
  entropy         QUINTILES fitted over all (material, sampled T) pairs.
Temperatures are sampled at 100..800 K in 100 K steps off the 160-point grid
(nearest grid point), and binned into 100 K-wide bins.  Emitting all 160 grid
points would be ~20x near-duplicate rows for one smooth curve.

Run:
    python -m data_pipeline.harvest_phonondb
"""
from __future__ import annotations

import glob
import json
import os
import re

import numpy as np
import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "phonondb")
PROC = os.path.join(DATA_ROOT, "processed", "phonondb")

MDR_HARM = os.path.join(RAW, "mdr_phonondb_README.md")
MDR_LTC = os.path.join(RAW, "mdr_phonondb_LTC_README.md")
PETRETTO = os.path.join(RAW, "phonon")

DOI_PETRETTO = "10.1038/sdata.2018.65"      # Petretto et al., Sci Data 5, 180065 (2018)
YEAR_PETRETTO = "2018"
# MDR PhononDB records carry NO DOI (field empty on every record sampled), so
# the doi column is left "" for those edges rather than fabricated. Togo's
# phonopy paper is the method citation, not a per-record identifier.
DOI_MDR = ""
YEAR_MDR = ""

_ELEM_RE = re.compile(r"([A-Z][a-z]?)")
_ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|")
_SG_RE = re.compile(r"^(.*?)\s*\((\d+)\)\s*$")

# temperatures (K) sampled off the 160-point grid
T_TARGETS = [100, 200, 300, 400, 500, 600, 700, 800]


def _norm(s) -> str:
    return re.sub(r"\s+", "_", str(s).strip().lower())


def _elements(formula: str) -> list[str]:
    return sorted(set(_ELEM_RE.findall(str(formula))))


def crystal_system_from_number(n: int) -> str | None:
    """International Tables space-group number -> crystal system."""
    if not n:
        return None
    for hi, name in ((2, "triclinic"), (15, "monoclinic"), (74, "orthorhombic"),
                     (142, "tetragonal"), (167, "trigonal"), (194, "hexagonal"),
                     (230, "cubic")):
        if n <= hi:
            return name
    return None


# ---------------------------------------------------------------------------
# Bin helpers
# ---------------------------------------------------------------------------
def _range_bin(v, edges, prop, unit_id, unit_txt):
    """edges = ascending cut points; returns (bin_id, bin_text)."""
    if v is None or (isinstance(v, float) and v != v):
        return None
    # '.' -> 'p' so bin ids stay in the same house style as the quantile bins
    # (e.g. 'acoustic_sum_rule_breaking_0p1_1_cm1', not '..._0.1_1_cm1').
    fmt = lambda x: str(x).replace("-", "m").replace(".", "p")
    lo = None
    for e in edges:
        if v < e:
            hi = e
            break
        lo = e
    else:
        return (f"{prop}_{fmt(edges[-1])}_inf_{unit_id}", f">{edges[-1]} {unit_txt}")
    if lo is None:
        return (f"{prop}_0_{fmt(hi)}_{unit_id}", f"0-{hi} {unit_txt}")
    return (f"{prop}_{fmt(lo)}_{fmt(hi)}_{unit_id}", f"{lo}-{hi} {unit_txt}")


def _quintile_binner(vals, prop, unit_id, unit_txt, nd=0):
    a = np.asarray([x for x in vals if x is not None], dtype=float)
    e = np.quantile(a, [0.2, 0.4, 0.6, 0.8])
    cuts = [round(float(a.min()), nd)] + [round(float(x), nd) for x in e] + [round(float(a.max()), nd)]

    def fn(v):
        if v is None:
            return None
        k = int(np.searchsorted(e, v, side="right"))
        lo, hi = cuts[k], cuts[k + 1]
        return (f"{prop}_{lo}_{hi}_{unit_id}".replace("-", "m").replace(".", "p"),
                f"{lo}-{hi} {unit_txt}")

    return fn, cuts


# ---------------------------------------------------------------------------
def _parse_mdr(path: str) -> list[dict]:
    """Parse the '| MP id | Name | Space group type (N) | ...' manifest table."""
    out = []
    if not os.path.exists(path):
        print(f"[warn] missing manifest {path}")
        return out
    with open(path) as f:
        for line in f:
            m = _ROW_RE.match(line)
            if not m:
                continue
            mpid, name, sg = m.group(1), m.group(2).strip(), m.group(3).strip()
            sm = _SG_RE.match(sg)
            out.append({
                "mp": f"mp-{mpid}",
                "formula": name,
                "sg_symbol": sm.group(1).strip() if sm else sg,
                "sg_number": int(sm.group(2)) if sm else None,
            })
    return out


def build_triples() -> pd.DataFrame:
    rows: list[tuple] = []

    def emit(hid, htext, htype, rel, rtext, tid, ttext, ttype, dom, prov, year, doi):
        rows.append((hid, rel, tid, htext, rtext, ttext, htype, ttype, dom, prov, year, doi))

    seen_material_meta: set[str] = set()

    # ---------------- A) MDR manifests ----------------
    harm = _parse_mdr(MDR_HARM)
    ltc = _parse_mdr(MDR_LTC)
    print(f"[mdr] harmonic={len(harm)}  LTC={len(ltc)}")

    for recs, tag, prop_id, prop_txt, method_id, method_txt in [
        (harm, "phonondb_harmonic", "harmonic_phonons", "harmonic phonons",
         "finite_displacement_pbesol_vasp_phonopy",
         "finite displacement (VASP + phonopy, PBEsol)"),
        (ltc, "phonondb_ltc", "lattice_thermal_conductivity", "lattice thermal conductivity",
         "phono3py_pbesol", "phono3py anharmonic (PBEsol)"),
    ]:
        for r in recs:
            hid = f"mat:{r['mp']}"
            htext = r["formula"]
            dom, prov = "phonondb_mdr", f"phonondb_mdr#{tag}#{r['mp']}"
            M = "Material"

            # structural facts once per material (the two manifests overlap)
            if r["mp"] not in seen_material_meta:
                seen_material_meta.add(r["mp"])
                for el in _elements(r["formula"]):
                    emit(hid, htext, M, "contains_element", "contains element",
                         f"elem:{_norm(el)}", el, "Element", dom, prov, YEAR_MDR, DOI_MDR)
                if r["sg_symbol"]:
                    emit(hid, htext, M, "has_space_group", "has space group",
                         f"class:spacegroup_{_norm(r['sg_symbol'])}", r["sg_symbol"],
                         "Class", dom, prov, YEAR_MDR, DOI_MDR)
                cs = crystal_system_from_number(r["sg_number"])
                if cs:
                    emit(hid, htext, M, "has_crystal_system", "has crystal system",
                         f"class:crystal_system_{cs}", cs, "Class", dom, prov, YEAR_MDR, DOI_MDR)

            # reified calculation event
            mid = f"meas:{r['mp']}_{tag}"
            mtext = f"{r['formula']} {prop_txt} calculation"
            emit(hid, htext, M, "has_calculation", "has calculation",
                 mid, mtext, "Calculation", dom, prov, YEAR_MDR, DOI_MDR)
            emit(mid, mtext, "Calculation", "used_method", "used method",
                 f"class:method_{method_id}", method_txt, "Class", dom, prov, YEAR_MDR, DOI_MDR)
            emit(mid, mtext, "Calculation", "computes_property", "computes property",
                 f"class:{prop_id}", prop_txt, "Class", dom, prov, YEAR_MDR, DOI_MDR)

    # ---------------- B) Petretto parsed phonon data ----------------
    files = sorted(glob.glob(os.path.join(PETRETTO, "mp-*.json")))
    print(f"[petretto] {len(files)} materials")
    if not files:
        print(f"[warn] no Petretto json under {PETRETTO} — see the download commands above")

    docs = []
    for f in files:
        try:
            docs.append(json.load(open(f)))
        except Exception as e:
            print(f"[warn] unreadable {f}: {e}")

    # fit entropy quintiles over all (material, sampled T) pairs
    ent_vals = []
    for d in docs:
        t = d.get("thermo") or {}
        if not t.get("temperature"):
            continue
        T = np.asarray(t["temperature"], dtype=float)
        for tt in T_TARGETS:
            ent_vals.append(float(t["entropy"][int(np.argmin(np.abs(T - tt)))]))
    ent_fn, ent_cuts = _quintile_binner(ent_vals, "entropy", "j_k_mol", "J/K/mol")
    print(f"[bins] entropy quintile edges = {ent_cuts}")

    MDOM = "phonondb_petretto"
    METHOD = ("class:method_dfpt_abinit_pbe", "DFPT (ABINIT, PBE)")

    for d in docs:
        meta = d.get("metadata") or {}
        mp = meta.get("material_id")
        if not mp:
            continue
        hid = f"mat:{mp}"
        htext = str(meta.get("formula") or mp)
        prov = f"phonondb_petretto#{mp}"
        M = "Material"
        Y, DO = YEAR_PETRETTO, DOI_PETRETTO

        for el in _elements(meta.get("formula")):
            emit(hid, htext, M, "contains_element", "contains element",
                 f"elem:{_norm(el)}", el, "Element", MDOM, prov, Y, DO)

        pg = meta.get("point_group")
        if pg:
            emit(hid, htext, M, "has_point_group", "has point group",
                 f"class:point_group_{_norm(pg)}", str(pg), "Class", MDOM, prov, Y, DO)

        # NB: do NOT read a space group out of meta['structure']. That CIF is a
        # pymatgen-written P1 cell with the symmetry stripped -- ALL 1,521 records
        # say "P 1" -- so emitting it would assert 1,521 false space groups and
        # directly contradict the real MDR symbols for the 1,265 materials the two
        # sources share. metadata['point_group'] IS a genuine field and is used above.

        ph = d.get("phonon") or {}
        flags = d.get("flags") or {}

        neg = flags.get("has_neg_fr")
        if neg is not None:
            lab = "has_imaginary_modes" if neg else "dynamically_stable"
            emit(hid, htext, M, "has_dynamical_stability", "has dynamical stability",
                 f"class:{lab}", lab.replace("_", " "), "Class", MDOM, prov, Y, DO)

        try:
            mx = float(np.nanmax(np.asarray(ph["ph_bandstructure"], dtype=float)))
        except Exception:
            mx = None
        b = _range_bin(mx, [200, 400, 600, 1000, 2000], "max_phonon_frequency", "cm1", "cm^-1")
        if b:
            emit(hid, htext, M, "has_max_phonon_frequency", "has max phonon frequency",
                 f"bin:{b[0]}", b[1], "Bin", MDOM, prov, Y, DO)

        b = _range_bin(ph.get("asr_breaking"), [0.1, 1, 10, 100],
                       "acoustic_sum_rule_breaking", "cm1", "cm^-1")
        if b:
            emit(hid, htext, M, "has_acoustic_sum_rule_breaking",
                 "has acoustic sum rule breaking", f"bin:{b[0]}", b[1], "Bin", MDOM, prov, Y, DO)

        eps = (d.get("dielectric") or {}).get("eps_total")
        if eps:
            try:
                ev = float(np.trace(np.asarray(eps, dtype=float)) / 3.0)
            except Exception:
                ev = None
            b = _range_bin(ev, [5, 10, 20, 50], "dielectric_constant", "rel", "(relative)")
            if b:
                emit(hid, htext, M, "has_dielectric_constant", "has dielectric constant",
                     f"bin:{b[0]}", b[1], "Bin", MDOM, prov, Y, DO)

        # ---- reified temperature-dependent thermodynamics ----
        t = d.get("thermo") or {}
        if not t.get("temperature"):
            continue
        T = np.asarray(t["temperature"], dtype=float)
        nsites = max(1, int(meta.get("nsites") or 1))
        for tt in T_TARGETS:
            i = int(np.argmin(np.abs(T - tt)))
            mid = f"meas:{mp}_thermo_{tt}k"
            mtext = f"{htext} harmonic thermodynamics at {tt} K"
            emit(hid, htext, M, "has_measurement", "has measurement",
                 mid, mtext, "Measurement", MDOM, prov, Y, DO)
            emit(mid, mtext, "Measurement", "measures_property", "measures property",
                 "class:harmonic_thermodynamics", "harmonic thermodynamics", "Class",
                 MDOM, prov, Y, DO)
            emit(mid, mtext, "Measurement", "used_method", "used method",
                 METHOD[0], METHOD[1], "Class", MDOM, prov, Y, DO)
            emit(mid, mtext, "Measurement", "at_temperature_bin", "at temperature bin",
                 f"bin:temperature_{tt-50}_{tt+50}_k", f"{tt-50}-{tt+50} K", "Bin",
                 MDOM, prov, Y, DO)

            cv = float(t["C_v"][i]) / nsites          # -> J/K/mol-atom
            b = _range_bin(cv, [5, 10, 15, 20], "heat_capacity", "j_k_mol_atom", "J/K/mol-atom")
            if b:
                emit(mid, mtext, "Measurement", "has_heat_capacity", "has heat capacity",
                     f"bin:{b[0]}", b[1], "Bin", MDOM, prov, Y, DO)

            b = ent_fn(float(t["entropy"][i]))
            if b:
                emit(mid, mtext, "Measurement", "has_entropy", "has entropy",
                     f"bin:{b[0]}", b[1], "Bin", MDOM, prov, Y, DO)

    df = pd.DataFrame(rows, columns=COLUMNS + ["year", "doi"])
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    return df


def harvest_phonondb() -> dict:
    df = build_triples()
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[phonondb] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:32} {n}")
    print("  per-source split:")
    for dom, n in df["source_domain"].value_counts().items():
        print(f"    {dom:24} {n}")
    mats = df.loc[df.head_id.str.startswith("mat:"), "head_id"]
    print(f"  distinct materials: {mats.nunique()}")
    return stats


if __name__ == "__main__":
    harvest_phonondb()
