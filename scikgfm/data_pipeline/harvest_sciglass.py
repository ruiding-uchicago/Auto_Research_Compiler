"""Phase 0 — SciGlass harvest  (id="sciglass", domain: glass).

Biggest brand-new independent subdomain: inorganic **glass** compositions and
their measured physical properties (glass-transition temperature, density,
refractive index, Abbe number, thermal expansion, liquidus / softening points,
…).  This is disjoint from every other KG in the registry (batteries, 2D
materials, catalysts, MOFs, biomedical) — a genuine far-transfer subdomain.

Source
------
EPAM SciGlass, the largest public glass-property database (~422 k glass
compositions, ODbL): https://github.com/epam/SciGlass .  The official release
ships the data as two **MS Access 2.0 (Jet 2.0)** databases inside
``select.zip`` (select.MDB, 1.0 GB) and ``Property.zip`` (Property.mdb).

Both raw MDBs were downloaded and cached (see ``data/raw/sciglass/*.MDB``),
but Jet 2.0 is unreadable by every reader available on this platform:
  * ``mdbtools`` 1.0.1  -> "Couldn't open database" (mdbtools supports Jet 3/4
    only; the file lacks the "Standard Jet DB" magic).
  * ``access_parser`` (pure-python) -> header ConstError (expects Jet 3/4 magic
    ``\\x00\\x01\\x00\\x00``; SciGlass Jet 2.0 begins ``\\x01\\x00\\x00\\x00``).
  * Jackcess 4.0.5 + jackcess-encrypt (Java) -> decodes the page obfuscation but
    then fails on the Jet-2.0 on-disk structures ("Unrecognized map type: 75").

The maintainer of GlassPy publishes a faithful **plain-text fork** of the exact
same EPAM SciGlass database (same ODbL data, tables dumped verbatim to CSV):
https://github.com/drcassar/SciGlass .  We harvest from that fork's
``sciglass/select/SciGK.csv.zip`` — the master property table (422 949 rows ×
186 cols): oxide composition (mol %) columns + measured properties + Author /
Year metadata.  Both the original Jet-2.0 MDBs *and* the text-fork CSVs are
cached under ``data/raw/sciglass/`` and reused on retry.

KG model  (entity-attribute-value + relational composition edges)
----------------------------------------------------------------
Node ``glass:<ID>`` (type GlassComposition), ID = KOD*1e8 + GLASNO.
  * (glass)-[contains_oxide]->(oxide)            oxide mol% >= 1, top-5   [relational, type Oxide]
  * (glass)-[has_major_component]->(oxide)       dominant oxide            [relational]
  * (glass)-[has_glass_class]->(glassclass)      structural family label   [relational, type GlassClass]
  * (glass)-[has_<property>]->(<prop>_class)      measured property, binned into readable classes
Properties (physically plausible ranges enforced; absurd values dropped, never
fabricated): glass-transition temperature, density, refractive index nd, Abbe
number, thermal expansion, liquidus temperature, softening temperature, melting
temperature.  ``year`` = publication Year (present for all rows, 1878-2019);
``doi`` = "" (SciGlass carries author/year references but no DOIs).

To keep a *real* KG rather than the full 422 k dump, a deterministic random
sample (seed 42) of qualifying glasses (>=1 valid measured property) is taken,
sized so the emitted triple count lands well inside the 5 k-200 k target.

Outputs (additive; only data/{raw,processed}/sciglass/ + this file are touched)
    data/processed/sciglass/triples.parquet   (12-col schema)
    data/processed/sciglass/entities.tsv
    data/processed/sciglass/relations.tsv

Run:
    python -m data_pipeline.harvest_sciglass
"""
from __future__ import annotations

import os
import re
import zipfile

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "sciglass")
OUT = os.path.join(DATA_ROOT, "processed", "sciglass")
_TEXT = os.path.join(RAW, "text")
_SCIGK_ZIP = os.path.join(_TEXT, "select", "SciGK.csv.zip")

# plain-text fork (same EPAM SciGlass ODbL data), used because Jet 2.0 MDB is
# unreadable on this platform (see module docstring).
_FORK_RAW = "https://raw.githubusercontent.com/drcassar/SciGlass/master/sciglass"

SAMPLE_N = 22000       # qualifying glasses to keep -> ~1.5e5 triples
SEED = 42

# ---------------------------------------------------------------------------
# Oxide composition columns  ->  readable formula.  Only genuine single oxides
# (the grouping / sum columns like RO, R2O, FemOn, *mOn are excluded).
# ---------------------------------------------------------------------------
_OXIDES: dict[str, str] = {
    "SIO2": "SiO2", "AL2O3": "Al2O3", "B2O3": "B2O3", "CAO": "CaO",
    "K2O": "K2O", "NA2O": "Na2O", "PBO": "PbO", "Li2O": "Li2O",
    "MgO": "MgO", "SRO": "SrO", "BAO": "BaO", "ZNO": "ZnO",
    "P2O5": "P2O5", "GEO2": "GeO2", "ZRO2": "ZrO2", "TIO2": "TiO2",
    "TEO2": "TeO2", "Bi2O3": "Bi2O3", "WO3": "WO3",
}

# ---------------------------------------------------------------------------
# Property config:
#   column -> (relation_id, relation_text, tail_type, (valid_min, valid_max),
#              [(upper_bound, class_label), ...  last label used for the tail])
# Bins are inclusive-upper, evaluated in order; the final tuple's label is the
# catch-all for the top bin (bound = +inf).
# ---------------------------------------------------------------------------
_INF = float("inf")
_PROPS: dict[str, tuple] = {
    "TG": ("has_glass_transition_temperature", "has glass transition temperature",
           "tg_class", (200.0, 1300.0),
           [(350, "very-low"), (450, "low"), (600, "medium"),
            (750, "high"), (_INF, "very-high")]),
    "DENSITY": ("has_density", "has density", "density_class", (1.5, 8.0),
                [(2.5, "low"), (3.5, "medium"), (5.0, "high"),
                 (_INF, "very-high")]),
    "ND300": ("has_refractive_index", "has refractive index",
              "refractive_index_class", (1.3, 3.2),
              [(1.5, "low"), (1.7, "medium"), (2.0, "high"),
               (_INF, "very-high")]),
    "NUD300": ("has_abbe_number", "has abbe number", "abbe_class", (10.0, 100.0),
               [(30, "low"), (50, "medium"), (70, "high"), (_INF, "very-high")]),
    "ANY_TEC": ("has_thermal_expansion", "has thermal expansion",
                "thermal_expansion_class", (1.0, 300.0),
                [(50, "low"), (100, "medium"), (150, "high"),
                 (_INF, "very-high")]),
    "TLiq": ("has_liquidus_temperature", "has liquidus temperature",
             "liquidus_class", (300.0, 2500.0),
             [(800, "low"), (1200, "medium"), (1600, "high"),
              (_INF, "very-high")]),
    "Tsoft": ("has_softening_temperature", "has softening temperature",
              "softening_class", (300.0, 1300.0),
              [(500, "low"), (650, "medium"), (800, "high"),
               (_INF, "very-high")]),
    "Tm": ("has_melting_temperature", "has melting temperature",
           "melting_class", (300.0, 2500.0),
           [(800, "low"), (1200, "medium"), (1600, "high"),
            (_INF, "very-high")]),
}


def _bin(value: float, bins: list) -> str:
    for upper, label in bins:
        if value <= upper:
            return label
    return bins[-1][1]


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return s or "na"


def _ensure_raw() -> None:
    """Download the text-fork SciGK table if not already cached."""
    if os.path.exists(_SCIGK_ZIP):
        return
    import urllib.request
    os.makedirs(os.path.dirname(_SCIGK_ZIP), exist_ok=True)
    url = f"{_FORK_RAW}/select/SciGK.csv.zip"
    print(f"[sciglass] downloading {url}")
    urllib.request.urlretrieve(url, _SCIGK_ZIP)


def harvest_sciglass() -> dict:
    _ensure_raw()
    os.makedirs(OUT, exist_ok=True)

    # -- load master property table -------------------------------------------
    with zipfile.ZipFile(_SCIGK_ZIP) as z:
        with z.open("SciGK.csv") as fh:
            df = pd.read_csv(fh, sep="\t", low_memory=False, encoding="latin-1")
    assert {"KOD", "GLASNO"} <= set(df.columns), "unexpected SciGK schema"

    # stable per-glass ID (matches GlassPy's ID convention)
    df["ID"] = df["KOD"].astype("int64") * 100000000 + df["GLASNO"].astype("int64")
    df = df.drop_duplicates("ID", keep="first").reset_index(drop=True)

    # coerce numeric columns we use
    for c in list(_OXIDES) + list(_PROPS):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["Year"] = pd.to_numeric(df.get("Year"), errors="coerce")

    # -- qualifying pool: >=1 physically-valid measured property --------------
    valid = pd.Series(0, index=df.index)
    for col, (_, _, _, (lo, hi), _) in _PROPS.items():
        if col in df.columns:
            valid = valid + ((df[col] >= lo) & (df[col] <= hi)).astype(int)
    pool = df[valid >= 1]
    n_take = min(SAMPLE_N, len(pool))
    sample = pool.sample(n=n_take, random_state=SEED).reset_index(drop=True)

    # -- emit triples ---------------------------------------------------------
    rows: list[dict] = []

    def add(hid, rid, rtext, tid, htext, ttext, htype, ttype, year):
        rows.append(dict(
            head_id=hid, relation_id=rid, tail_id=tid,
            head_text=htext, relation_text=rtext, tail_text=ttext,
            head_type=htype, tail_type=ttype,
            source_domain="sciglass", provenance=f"sciglass#{hid.split(':',1)[1]}",
            year=year, doi="",
        ))

    ox_cols = [c for c in _OXIDES if c in sample.columns]

    for r in sample.itertuples(index=False):
        rd = r._asdict()
        gid = int(rd["ID"])
        hid = f"glass:{gid}"
        year = "" if pd.isna(rd.get("Year")) else str(int(rd["Year"]))

        # composition: oxides present (mol% >= 1), keep top 5 by content
        present = [(c, float(rd[c])) for c in ox_cols
                   if pd.notna(rd[c]) and rd[c] >= 1.0]
        present.sort(key=lambda t: t[1], reverse=True)
        top = present[:5]

        # readable composition label from top-3 oxides (rounded mol%)
        label = "".join(f"{round(v)}{_OXIDES[c]}·"
                         for c, v in top[:3]).rstrip("·")
        htext = f"{label} glass" if label else f"SciGlass {gid}"

        for c, v in top:
            oid = f"oxide:{_slug(_OXIDES[c])}"
            add(hid, "contains_oxide", "contains oxide", oid,
                htext, _OXIDES[c], "GlassComposition", "Oxide", year)

        if top:  # dominant former
            c0, _ = top[0]
            add(hid, "has_major_component", "has major component",
                f"oxide:{_slug(_OXIDES[c0])}", htext, _OXIDES[c0],
                "GlassComposition", "Oxide", year)

        # structural family
        gclass = rd.get("Glass_Class")
        if isinstance(gclass, str) and gclass.strip():
            add(hid, "has_glass_class", "has glass class",
                f"glassclass:{_slug(gclass)}", htext, gclass.strip(),
                "GlassComposition", "GlassClass", year)

        # measured properties (binned)
        for col, (rid, rtext, ttype, (lo, hi), bins) in _PROPS.items():
            if col not in sample.columns:
                continue
            v = rd[col]
            if pd.isna(v) or v < lo or v > hi:
                continue
            cls = _bin(float(v), bins)
            add(hid, rid, rtext, f"{ttype}:{cls}", htext, cls,
                "GlassComposition", ttype, year)

    triples = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi",
    ])
    assert len(triples) > 0, "no triples produced"

    # -- entities.tsv ---------------------------------------------------------
    ent = pd.concat([
        triples[["head_id", "head_text", "head_type"]].rename(
            columns={"head_id": "id", "head_text": "text", "head_type": "type"}),
        triples[["tail_id", "tail_text", "tail_type"]].rename(
            columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}),
    ]).drop_duplicates("id").sort_values("id").reset_index(drop=True)

    rel = (triples[["relation_id", "relation_text"]]
           .drop_duplicates("relation_id")
           .sort_values("relation_id").reset_index(drop=True))

    # -- write ----------------------------------------------------------------
    triples.to_parquet(os.path.join(OUT, "triples.parquet"), index=False)
    ent.to_csv(os.path.join(OUT, "entities.tsv"), sep="\t", index=False)
    rel.to_csv(os.path.join(OUT, "relations.tsv"), sep="\t", index=False)

    stats = dict(n_triples=len(triples), n_entities=len(ent),
                 n_relations=len(rel), n_glasses=n_take)
    print(f"[sciglass] glasses={n_take}  triples={len(triples)}  "
          f"entities={len(ent)}  relations={len(rel)}")
    print("[sciglass] relations:", ", ".join(rel["relation_id"]))
    yr = triples.loc[triples["year"].str.len() > 0, "year"].astype(int)
    if len(yr):
        print(f"[sciglass] year span: {yr.min()}-{yr.max()}")
    return stats


if __name__ == "__main__":
    harvest_sciglass()
