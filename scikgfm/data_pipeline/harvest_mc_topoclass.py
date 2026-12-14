"""Phase 0 harvest — topological classification of 35,608 materials (id="mc_topoclass").

Source
------
"Machine learning on multiple topological materials datasets", He, Marzari et al.

    Materials Cloud Archive record  gnv15-27a69
    https://archive.materialscloud.org/records/gnv15-27a69
    DOI (record)   10.24435/materialscloud:zk-gc
    OPTIMADE alias 10.24435/materialscloud:m0-zg  ->
                   https://optimade.materialscloud.org/archive/m0-zg
    published      2025-02-26
    retrieved_at   2026-07-18

Download (112 MB OPTIMADE JSON-Lines dump; the 540 MB topoclass.json.gz holds
the same records plus full band data and is not needed):

    mkdir -p data/raw/mc_topoclass
    curl -L -o data/raw/mc_topoclass/optimade.jsonl \
      "https://archive.materialscloud.org/records/gnv15-27a69/files/optimade.jsonl"

License
-------
CC-BY-4.0.  VERIFIED from the Archive REST API record metadata,
    GET https://archive.materialscloud.org/api/records/gnv15-27a69
    metadata.rights = [{"id": "cc-by-4.0",
                        "title": {"en": "Creative Commons Attribution 4.0 International"}}]

INDEPENDENT CAMPAIGN — evidence, and honest lineage
---------------------------------------------------
This record's contribution is a RECONCILED topological classification: the
authors merged the DFT topology results of Materiae with those of the
Topological Materials Database (TQC / symmetry-indicator theory) into one
35,608-material table, and — crucially — kept BOTH labels per material plus a
flag saying whether the two datasets agree.  14,231 entries are in both
("M&T"), 11,452 only in Materiae ("M/T"), 9,925 only in the TQC database
("T/M").  Two independent theoretical classifications of the same crystal, side
by side with their (dis)agreement, is a relation semantics that exists nowhere
else in this corpus.

NOT independent, and stated plainly: the crystal STRUCTURES are inherited (they
trace to ICSD and the Materials Project — 30,486 entries carry an mp-id, 24,156
an ICSD id), and the two topological labels are upstream DFT results, not
recomputed here.  We therefore emit the cross-database identifiers as explicit
`xref:` nodes rather than silently absorbing them, so any overlap analysis
against another KG can be done on ids instead of guessed from formulas.

NEW ID PREFIX (declared per harvest conventions section 2): `xref:` for an identifier
in a foreign database, entity type `Xref`.  None of the sanctioned prefixes fit
— an mp-id is not a material, an element, a class value or a bin; it is a
pointer.  Using `mat:` would assert that mp-703521 is a *different material*
from the one it identifies, which is exactly backwards.

KG design
---------
    (mat)-[contains_element]->(elem:<sym>)
    (mat)-[has_topological_class]->(class:materiae_<label>)      Materiae / DFT
    (mat)-[has_tqc_class]->(class:tqc_<label>)                   TQC theory
    (mat)-[has_classification_agreement]->(class:in_both_datasets|
                                                  materiae_only|tqc_only)
    (mat)-[has_materials_project_id]->(xref:mp-<n>)              LINEAGE
    (mat)-[has_icsd_id]->(xref:icsd-<n>)                         LINEAGE
    (mat)-[has_element_count]->(bin:nelements_...)
    (mat)-[has_site_count]->(bin:nsites_...)

Label vocabularies, kept verbatim from the source (both are small closed
vocabularies, so they are `class:` values, never free text):
  Materiae `_optimake_mat_type`: TrI (trivial insulator, 23,753) ·
      HSPSM (high-symmetry-point semimetal, 3,915) ·
      HSLSM (high-symmetry-line semimetal, 3,348) ·
      TI (topological insulator, 2,748) · TCI (topological crystalline
      insulator, 1,844)
  TQC `_optimake_tqc_type`: LCEBR (16,335) · ESFD (2,538) · ES (2,177) ·
      SEBR (1,599) · NLC (1,507); 11,452 entries have the literal string "nan"
      (not in that dataset) and emit NO tqc edge — an absent label is not a
      label, and fabricating one would be the "stripped placeholder value" trap.

Binning
-------
The only continuous-ish quantities are counts, binned on PHYSICALLY MEANINGFUL
boundaries rather than quantiles:
  element count  1 (elemental) / 2 (binary) / 3 (ternary) / 4 (quaternary) / >=5
  site count     <=4 / 5-8 / 9-16 / 17-32 / 33-64 / >64 atoms per cell

No measurement events are reified: a topological class is a property of the
crystal, not of a measurement under conditions, and the two classifications are
distinguished by RELATION (`has_topological_class` vs `has_tqc_class`) because
they are different theories, not different conditions of one theory.

Trajectory data: none.

Run:
    python -m data_pipeline.harvest_mc_topoclass
"""
from __future__ import annotations

import json
import os
import re

import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "mc_topoclass")
PROC = os.path.join(DATA_ROOT, "processed", "mc_topoclass")
JSONL = os.path.join(RAW, "optimade.jsonl")

SOURCE_DOMAIN = "mc_topoclass"
DOI = "10.24435/materialscloud:zk-gc"
YEAR = "2025"

MATERIAE = {
    "TrI": "trivial insulator",
    "TI": "topological insulator",
    "TCI": "topological crystalline insulator",
    "HSPSM": "high-symmetry-point semimetal",
    "HSLSM": "high-symmetry-line semimetal",
}
TQC = {
    "LCEBR": "linear combination of elementary band representations (trivial)",
    "ES": "enforced semimetal",
    "ESFD": "enforced semimetal with Fermi degeneracy",
    "SEBR": "split elementary band representation",
    "NLC": "not a linear combination of EBRs",
}
SUBSET = {
    "M&T": ("in_both_datasets", "in both Materiae and the Topological Materials Database"),
    "M/T": ("materiae_only", "in Materiae only"),
    "T/M": ("tqc_only", "in the Topological Materials Database only"),
}

_MISSING = {"", "nan", "none", "null", "na", "-"}


def _norm(s) -> str:
    s = re.sub(r"\s+", "_", str(s).strip().lower())
    return re.sub(r"[^a-z0-9_.+\-]", "", s)


def _present(v) -> str | None:
    s = str(v).strip()
    return None if s.lower() in _MISSING else s


def _nelem_bin(n):
    if n is None:
        return None
    n = int(n)
    return {1: ("nelements_1", "1 element (elemental)"),
            2: ("nelements_2", "2 elements (binary)"),
            3: ("nelements_3", "3 elements (ternary)"),
            4: ("nelements_4", "4 elements (quaternary)")}.get(
        n, ("nelements_5_inf", "5 or more elements"))


def _nsites_bin(n):
    if n is None:
        return None
    n = int(n)
    for hi, bid, txt in [(4, "nsites_1_4", "1-4 atoms/cell"),
                         (8, "nsites_5_8", "5-8 atoms/cell"),
                         (16, "nsites_9_16", "9-16 atoms/cell"),
                         (32, "nsites_17_32", "17-32 atoms/cell"),
                         (64, "nsites_33_64", "33-64 atoms/cell")]:
        if n <= hi:
            return bid, txt
    return "nsites_65_inf", ">64 atoms/cell"


def build_triples(recs) -> pd.DataFrame:
    rows: list[tuple] = []

    def emit(hid, htext, htype, rel, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rel, tid, htext, rtext, ttext, htype, ttype,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    for rid, a in recs:
        hid = f"mat:{_norm(rid)}"
        formula = _present(a.get("chemical_formula_reduced")) or rid
        htext = f"{formula} ({rid})"
        prov = f"mc_topoclass#{rid}"
        M = "Material"

        for el in sorted(set(a.get("elements") or [])):
            emit(hid, htext, M, "contains_element", "contains element",
                 f"elem:{_norm(el)}", str(el), "Element", prov)

        mt = _present(a.get("_optimake_mat_type"))
        if mt and mt in MATERIAE:
            emit(hid, htext, M, "has_topological_class", "has topological class",
                 f"class:materiae_{_norm(mt)}", f"{mt} ({MATERIAE[mt]})", "Class", prov)
        tq = _present(a.get("_optimake_tqc_type"))
        if tq and tq in TQC:
            emit(hid, htext, M, "has_tqc_class", "has tqc class",
                 f"class:tqc_{_norm(tq)}", f"{tq} ({TQC[tq]})", "Class", prov)
        sub = _present(a.get("_optimake_subset"))
        if sub and sub in SUBSET:
            cid, ctxt = SUBSET[sub]
            emit(hid, htext, M, "has_classification_agreement",
                 "has classification agreement", f"class:{cid}", ctxt, "Class", prov)

        mp = _present(a.get("_optimake_mp_id"))
        if mp:
            emit(hid, htext, M, "has_materials_project_id",
                 "has materials project id", f"xref:{_norm(mp)}", mp, "Xref", prov)
        icsd = _present(a.get("_optimake_icsd_id"))
        if icsd:
            icsd = icsd if icsd.lower().startswith("icsd") else f"icsd-{icsd}"
            emit(hid, htext, M, "has_icsd_id", "has icsd id",
                 f"xref:{_norm(icsd)}", icsd, "Xref", prov)

        b = _nelem_bin(a.get("nelements"))
        if b:
            emit(hid, htext, M, "has_element_count", "has element count",
                 f"bin:{b[0]}", b[1], "Bin", prov)
        b = _nsites_bin(a.get("nsites"))
        if b:
            emit(hid, htext, M, "has_site_count", "has site count",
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


def _read_jsonl(path):
    """Yield (id, attributes) for every OPTIMADE structure entry.

    The first two lines of an OPTIMADE JSON-Lines dump are the header and the
    property-definition block, not data; they carry no 'attributes' key, so we
    filter structurally rather than by line number.
    """
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            if d.get("type") != "structures" or "attributes" not in d:
                continue
            yield str(d["id"]), d["attributes"]


def harvest_mc_topoclass() -> dict:
    if not os.path.exists(JSONL):
        raise SystemExit(f"missing {JSONL} — see the download command in this file's docstring")
    recs = list(_read_jsonl(JSONL))
    ids = {r for r, _ in recs}
    assert len(ids) == len(recs), f"duplicate structure ids in the dump ({len(recs) - len(ids)})"
    print(f"[load] {len(recs)} classified materials")
    df = build_triples(recs)
    assert_ids_injective(df)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[mc_topoclass] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:32} {n}")
    return stats


if __name__ == "__main__":
    harvest_mc_topoclass()
