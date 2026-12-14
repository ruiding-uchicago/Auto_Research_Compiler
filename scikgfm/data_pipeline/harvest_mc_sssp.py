"""Phase 0 harvest — SSSP: Standard Solid State Pseudopotentials library (id="mc_sssp").

Source
------
"A Standard Solid State Pseudopotentials (SSSP) library optimized for precision
and efficiency", Prandini, Marrazzo, Castelli, Mounet, Sohier, Bercx, Huber,
Marzari (THEOS / MARVEL, EPFL).

    Materials Cloud Archive record  rcyfm-68h65
    https://archive.materialscloud.org/records/rcyfm-68h65
    DOI (record)  10.24435/materialscloud:f3-ym
    published     2023-04-13
    retrieved_at  2026-07-18
    paper         10.1038/s41524-018-0127-2 (npj Comput. Mater. 4, 72 (2018))

Download (14 small JSON metadata files + the license file; the ~700 MB of
tarballs holding the actual .UPF files and the ~35 GB AiiDA provenance exports
are NOT needed and NOT downloaded):

    mkdir -p data/raw/mc_sssp
    for v in 1.0_PBE_efficiency 1.0_PBE_precision \
             1.1.2_PBE_efficiency 1.1.2_PBE_precision \
             1.1.2_PBEsol_efficiency 1.1.2_PBEsol_precision \
             1.2.1_PBE_efficiency 1.2.1_PBE_precision \
             1.2.1_PBEsol_efficiency 1.2.1_PBEsol_precision \
             1.3.0_PBE_efficiency 1.3.0_PBE_precision \
             1.3.0_PBEsol_efficiency 1.3.0_PBEsol_precision ; do
      curl -L -o data/raw/mc_sssp/SSSP_$v.json \
        "https://archive.materialscloud.org/records/rcyfm-68h65/files/SSSP_$v.json"
    done
    curl -L -o data/raw/mc_sssp/LICENSE.txt \
      "https://archive.materialscloud.org/records/rcyfm-68h65/files/LICENSE.txt"

License
-------
CC-BY-4.0 for the record's data.  VERIFIED twice:

  (a) the Archive REST API record metadata,
      GET https://archive.materialscloud.org/api/records/rcyfm-68h65
      metadata.rights = [{"id": "cc-by-4.0",
                          "title": {"en": "Creative Commons Attribution 4.0 International"}}]

  (b) the record's own LICENSE.txt, first line, quoted verbatim:
      "The data provided in this entry/package is given under the Creative
       Commons Attribution 4.0 International (CC-BY-4.0) license ..., except
       for some of the pseudopotentials for which license details are given
       below."

  That carve-out concerns the pseudopotential FILES themselves (GBRV and
  Wentzcovitch are GPL-3, pslibrary is GPL-2+, SG15 is CC-BY-SA-4.0, PseudoDojo
  is CC-BY-4.0, Goedecker is CC-BY-3.0).  This KG redistributes NO .UPF file and
  no part of one: only the CC-BY-4.0 recommendation metadata (which element gets
  which pseudopotential, at which cutoffs, in which library version).  File
  identity is carried as the published MD5 and the file NAME, which are
  metadata, not the licensed content.

INDEPENDENT CAMPAIGN — evidence
-------------------------------
SSSP is not a materials-property database at all; it is the output of a
verification campaign over pseudopotentials.  The authors ran, for ~85-103
elements x ~10 candidate pseudopotential libraries, all-electron equation-of-
state comparisons plus plane-wave convergence tests on phonon frequencies, band
structure, cohesive energy and pressure, and published the winning
(pseudopotential, wavefunction cutoff, charge-density cutoff) triple per element
for each of 14 library builds.  Its entities are ELEMENTS, PSEUDOPOTENTIALS and
LIBRARIES — not compounds — so it shares essentially no entity vocabulary with
any structure/property KG in the corpus, and its relation vocabulary
(`recommends_pseudopotential`, `has_wavefunction_cutoff`, `has_dual`,
`optimized_for`) is methodological rather than physical.

KG design
---------
    (lib)-[has_library_version]->(class:sssp_version_<v>)
    (lib)-[uses_functional]->(class:functional_pbe|pbesol)
    (lib)-[optimized_for]->(class:protocol_efficiency|precision)

    (elem)-[has_pseudopotential_recommendation]->(meas:<lib>_<elem>)
    (meas)-[in_library]->(lib)
    (meas)-[recommends_pseudopotential]->(pot:<md5>)
    (meas)-[has_wavefunction_cutoff]->(bin:cutoff_wfc_...)
    (meas)-[has_charge_density_cutoff]->(bin:cutoff_rho_...)
    (meas)-[has_dual]->(bin:dual_...)

    (pot)-[for_element]->(elem)
    (pot)-[from_pseudopotential_family]->(class:family_<code>)

ID DISCIPLINE — why the pseudopotential id is the MD5, not the filename
-----------------------------------------------------------------------
A file NAME is NOT unique across the 14 library builds: 89 of the 259 distinct
filenames map to two different MD5s (e.g. `Al.pbe-n-kjpaw_psl.1.0.0.UPF` has
both cfc449ca... and dd5adf94...), because different library versions ship
differently-regenerated files under the same name.  Keying on the filename would
silently merge two physically different pseudopotentials into one node.  We key
on the MD5, which the data proves injective: 346 distinct MD5s, each with
exactly one filename and exactly one element.  (One MD5, 369b69be..., is labelled
both `GBRV-1.2` and `GBRV-1.4` — an upstream family-label inconsistency for a
byte-identical file. That is a tail-side multi-value, not a merge, so both edges
are kept.)

Binning
-------
All three quantities are Quantum ESPRESSO plane-wave convergence parameters
whose meaningful scale is fixed by the code, so the bins are PHYSICALLY
MEANINGFUL fixed edges, not quantiles:
  cutoff_wfc  <=30 / 30-45 / 45-60 / 60-80 / 80-100 / >100 Ry
  cutoff_rho  <=240 / 240-360 / 360-480 / 480-720 / 720-1000 / >1000 Ry
  dual        = cutoff_rho / cutoff_wfc; 4 is the norm-conserving value, 8 the
              standard ultrasoft/PAW value, 12+ the hard-augmentation value:
              ~4 / 4-8 / ~8 / 8-12 / >=12

No measurement events are reified beyond the recommendation event itself: a
recommendation is only meaningful relative to (library version, functional,
protocol), and those three conditions hang off the library node, exactly as
harvest conventions section 4 requires (there is no `has_cutoff_for_pbe_precision`
relation).

Run:
    python -m data_pipeline.harvest_mc_sssp
"""
from __future__ import annotations

import glob
import json
import os
import re

import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "mc_sssp")
PROC = os.path.join(DATA_ROOT, "processed", "mc_sssp")

SOURCE_DOMAIN = "mc_sssp"
DOI = "10.24435/materialscloud:f3-ym"
YEAR = "2023"

# SSSP_<version>_<functional>_<protocol>.json
_FILE_RE = re.compile(r"^SSSP_(?P<ver>[0-9.]+)_(?P<func>PBEsol|PBE)_(?P<proto>efficiency|precision)\.json$")


def _norm(s) -> str:
    s = re.sub(r"\s+", "_", str(s).strip().lower())
    return re.sub(r"[^a-z0-9_.+\-]", "", s)


def _wfc_bin(v):
    if v is None:
        return None
    for hi, bid, txt in [(30, "cutoff_wfc_0_30_ry", "<=30 Ry"),
                         (45, "cutoff_wfc_30_45_ry", "30-45 Ry"),
                         (60, "cutoff_wfc_45_60_ry", "45-60 Ry"),
                         (80, "cutoff_wfc_60_80_ry", "60-80 Ry"),
                         (100, "cutoff_wfc_80_100_ry", "80-100 Ry")]:
        if v <= hi:
            return bid, txt
    return "cutoff_wfc_100_inf_ry", ">100 Ry"


def _rho_bin(v):
    if v is None:
        return None
    for hi, bid, txt in [(240, "cutoff_rho_0_240_ry", "<=240 Ry"),
                         (360, "cutoff_rho_240_360_ry", "240-360 Ry"),
                         (480, "cutoff_rho_360_480_ry", "360-480 Ry"),
                         (720, "cutoff_rho_480_720_ry", "480-720 Ry"),
                         (1000, "cutoff_rho_720_1000_ry", "720-1000 Ry")]:
        if v <= hi:
            return bid, txt
    return "cutoff_rho_1000_inf_ry", ">1000 Ry"


def _dual_bin(v):
    """rho/wfc ratio. 4 = norm-conserving, 8 = standard US/PAW, >=12 = hard."""
    if v is None:
        return None
    if abs(v - 4.0) < 1e-6:
        return "dual_4_4", "4 (norm-conserving)"
    if v < 8.0:
        return "dual_4_8", "4-8"
    if abs(v - 8.0) < 1e-6:
        return "dual_8_8", "8 (standard ultrasoft/PAW)"
    if v < 12.0:
        return "dual_8_12", "8-12"
    return "dual_12_inf", ">=12 (hard augmentation)"


def build_triples(libs: list[tuple[str, str, str, dict]]) -> pd.DataFrame:
    rows: list[tuple] = []

    def emit(hid, htext, htype, rel, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rel, tid, htext, rtext, ttext, htype, ttype,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    seen_pot: set[str] = set()

    for ver, func, proto, data in libs:
        lib_id = f"lib:sssp_{_norm(ver)}_{_norm(func)}_{_norm(proto)}"
        lib_txt = f"SSSP {ver} {func} {proto}"
        prov_lib = f"mc_sssp#SSSP_{ver}_{func}_{proto}.json"

        emit(lib_id, lib_txt, "Library", "has_library_version", "has library version",
             f"class:sssp_version_{_norm(ver)}", f"SSSP {ver}", "Class", prov_lib)
        emit(lib_id, lib_txt, "Library", "uses_functional", "uses functional",
             f"class:functional_{_norm(func)}", func, "Class", prov_lib)
        emit(lib_id, lib_txt, "Library", "optimized_for", "optimized for",
             f"class:protocol_{_norm(proto)}", proto, "Class", prov_lib)

        for el, rec in data.items():
            el = str(el).strip()
            eid = f"elem:{_norm(el)}"
            md5 = str(rec.get("md5") or "").strip()
            fname = str(rec.get("filename") or "").strip()
            fam = str(rec.get("pseudopotential") or "").strip()
            wfc = rec.get("cutoff_wfc")
            rho = rec.get("cutoff_rho")
            prov = f"{prov_lib}#{el}"

            ev = f"meas:sssp_{_norm(ver)}_{_norm(func)}_{_norm(proto)}_{_norm(el)}"
            ev_txt = f"SSSP {ver} {func} {proto} recommendation for {el}"

            emit(eid, el, "Element", "has_pseudopotential_recommendation",
                 "has pseudopotential recommendation", ev, ev_txt, "Recommendation", prov)
            emit(ev, ev_txt, "Recommendation", "in_library", "in library",
                 lib_id, lib_txt, "Library", prov)

            if md5:
                pid = f"pot:{_norm(md5)}"
                emit(ev, ev_txt, "Recommendation", "recommends_pseudopotential",
                     "recommends pseudopotential", pid, fname or md5,
                     "Pseudopotential", prov)
                # element / family edges are properties of the FILE, emitted once
                key = f"{pid}|{fam}"
                if key not in seen_pot:
                    seen_pot.add(key)
                    emit(pid, fname or md5, "Pseudopotential", "for_element",
                         "for element", eid, el, "Element", prov)
                    if fam:
                        emit(pid, fname or md5, "Pseudopotential",
                             "from_pseudopotential_family", "from pseudopotential family",
                             f"class:family_{_norm(fam)}", fam, "Class", prov)

            b = _wfc_bin(wfc)
            if b:
                emit(ev, ev_txt, "Recommendation", "has_wavefunction_cutoff",
                     "has wavefunction cutoff", f"bin:{b[0]}", b[1], "Bin", prov)
            b = _rho_bin(rho)
            if b:
                emit(ev, ev_txt, "Recommendation", "has_charge_density_cutoff",
                     "has charge density cutoff", f"bin:{b[0]}", b[1], "Bin", prov)
            b = _dual_bin(None if not (wfc and rho) else float(rho) / float(wfc))
            if b:
                emit(ev, ev_txt, "Recommendation", "has_dual", "has dual",
                     f"bin:{b[0]}", b[1], "Bin", prov)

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


def harvest_mc_sssp() -> dict:
    libs = []
    for path in sorted(glob.glob(os.path.join(RAW, "SSSP_*.json"))):
        m = _FILE_RE.match(os.path.basename(path))
        if not m:
            continue
        with open(path) as fh:
            libs.append((m["ver"], m["func"], m["proto"], json.load(fh)))
    if not libs:
        raise SystemExit(f"no SSSP_*.json under {RAW} — see this file's docstring")
    print(f"[load] {len(libs)} library builds, "
          f"{sum(len(d) for *_, d in libs)} element recommendations")
    df = build_triples(libs)
    assert_ids_injective(df)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[mc_sssp] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:36} {n}")
    return stats


if __name__ == "__main__":
    harvest_mc_sssp()
