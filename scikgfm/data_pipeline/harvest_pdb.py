"""Phase 0 — pdb harvest (RCSB Protein Data Bank, structure METADATA, CC0).

The PDB (https://www.rcsb.org/) is the global archive of experimentally
determined 3-D structures of proteins, nucleic acids and complexes.  We harvest
STRUCTURE-LEVEL METADATA ONLY (never coordinate/CIF files): experimental
method, source organism, bound ligands, resolution and structural
classification.  This gives a "far" bio KG whose ``taxon:<ncbi_taxid>``
organism namespace bridges to the corpus-wide NCBI-taxonomy identifiers used by
cellosaurus / go / otol / ncbitaxon, while remaining distinct from the
small-molecule crystal KGs (cod / tcod, which key on ``cryst:``/elements).

Access strategy
---------------
Two public RCSB endpoints, no key, no login:

  1. Holdings list of every released entry id:
       GET https://data.rcsb.org/rest/v1/holdings/current/entry_ids   (~257 k ids)
  2. Batched structure metadata via the Data GraphQL API:
       POST https://data.rcsb.org/graphql   (entries(entry_ids:[...]) {...})
     One request returns full metadata for up to a few hundred entries, so we
     never touch a single coordinate file.

Both the entry-id list and every GraphQL batch are cached under
``data/raw/pdb/`` and REUSED on retry (metadata.jsonl is append-only and
resumable), so a re-run is cheap and does not re-hit the server.

Graph model (per structure record)
----------------------------------
    (structure)-[has_experimental_method]->(Class)   exptl.method  (>=1)
    (structure)-[from_organism]->(Taxon)             NCBI taxid per source organism
    (structure)-[contains_ligand]->(Ligand)          non-polymer HET component ids
    (structure)-[has_resolution_bin]->(Bin)          resolution_combined, QUARTILE-binned
    (structure)-[classified_as]->(Class)             struct_keywords.pdbx_keywords

IDS:  pdb:<4char_id>  ·  taxon:<ncbi>  (REUSED bridge namespace)  ·
      lig:<het_code>  ·  class:method/<slug>  (method)  ·  class:<slug> (class)  ·
      bin:resolution_<lo>_<hi>_a

Resolution is CONTINUOUS → binned into QUARTILES over the resolutions actually
present in the harvested set (harvest conventions §3).  Structures without a resolution
(some NMR / EM entries) simply carry no has_resolution_bin edge.  Method is a
plain categorical class (not reified) — it does not depend on measurement
conditions, so plain triples are correct (harvest conventions §4).

License: CC0 1.0 Universal Public Domain Dedication
         (https://www.rcsb.org/pages/policies — "CC0 1.0 Universal").
Every edge carries source_domain="pdb" and provenance="pdb#<ID>".

Outputs (additive; only touches data/{raw,processed}/pdb/):
    data/processed/pdb/triples.parquet   (12 cols)
    data/processed/pdb/entities.tsv      (id, text, type)
    data/processed/pdb/relations.tsv     (relation_id, relation_text)

Run:
    python -m data_pipeline.harvest_pdb
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request

import pandas as pd

# ---------------------------------------------------------------------------
# Paths / config
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed", "pdb")
RAW = os.path.join(DATA_ROOT, "raw", "pdb")
_IDS_JSON = os.path.join(RAW, "entry_ids.json")
_META_JSONL = os.path.join(RAW, "metadata.jsonl")

os.makedirs(RAW, exist_ok=True)
os.makedirs(PROC, exist_ok=True)

_MAILTO = os.environ.get("SCIKGFM_CONTACT_EMAIL", "")
_UA = {"User-Agent": f"KGFM-harvest ({_MAILTO})"}
_HOLDINGS = "https://data.rcsb.org/rest/v1/holdings/current/entry_ids"
_GRAPHQL = "https://data.rcsb.org/graphql"

_BATCH = 1000                # entries per GraphQL request
_MAX_TRIPLES = 2_000_000     # per-KG cap (harvest conventions §6)

_GQL = ("query($ids:[String!]!){entries(entry_ids:$ids){"
        "rcsb_id "
        "exptl{method} "
        "rcsb_entry_info{resolution_combined} "
        "struct_keywords{pdbx_keywords} "
        "polymer_entities{rcsb_entity_source_organism{ncbi_taxonomy_id ncbi_scientific_name}} "
        "nonpolymer_entities{nonpolymer_comp{chem_comp{id name}}}}}")


# ---------------------------------------------------------------------------
# Download helpers (cached + resumable)
# ---------------------------------------------------------------------------
def _fetch_entry_ids() -> list[str]:
    if os.path.exists(_IDS_JSON) and os.path.getsize(_IDS_JSON) > 0:
        return sorted(json.load(open(_IDS_JSON)))
    req = urllib.request.Request(_HOLDINGS, headers=_UA)
    with urllib.request.urlopen(req, timeout=180) as r:
        ids = json.load(r)
    json.dump(ids, open(_IDS_JSON, "w"))
    print(f"  fetched {len(ids)} entry ids")
    return sorted(ids)


def _post_batch(batch: list[str]) -> list[dict]:
    body = json.dumps({"query": _GQL, "variables": {"ids": batch}}).encode()
    hdr = {**_UA, "Content-Type": "application/json"}
    for attempt in range(5):
        try:
            req = urllib.request.Request(_GRAPHQL, data=body, headers=hdr)
            with urllib.request.urlopen(req, timeout=180) as r:
                out = json.load(r)
            return [e for e in (out.get("data", {}).get("entries") or []) if e]
        except Exception as e:  # noqa: BLE001
            if attempt == 4:
                print(f"  [warn] batch failed after retries ({batch[0]}..): {e}")
                return []
            time.sleep(2 * (attempt + 1))
    return []


def _fetch_all_metadata(ids: list[str]) -> list[dict]:
    """Fetch (cached, resumable) metadata for every entry id.

    metadata.jsonl is append-only: on restart we skip ids already recorded and
    continue from where we stopped, so a crash mid-harvest never re-hits the
    server for what we already have."""
    done: set[str] = set()
    if os.path.exists(_META_JSONL):
        with open(_META_JSONL) as f:
            for line in f:
                try:
                    done.add(json.loads(line)["rcsb_id"])
                except Exception:  # noqa: BLE001
                    continue
        print(f"  resume: {len(done)} entries already cached")

    todo = [i for i in ids if i not in done]
    if todo:
        with open(_META_JSONL, "a") as out:
            for i in range(0, len(todo), _BATCH):
                batch = todo[i:i + _BATCH]
                for e in _post_batch(batch):
                    out.write(json.dumps(e) + "\n")
                out.flush()
                if (i // _BATCH) % 5 == 0:
                    print(f"  fetched {i + len(batch)}/{len(todo)} remaining", flush=True)
                time.sleep(0.1)

    recs = []
    with open(_META_JSONL) as f:
        for line in f:
            try:
                recs.append(json.loads(line))
            except Exception:  # noqa: BLE001
                continue
    return recs


# ---------------------------------------------------------------------------
# Normalization helpers
# ---------------------------------------------------------------------------
def _slug(text: str, maxlen: int = 90) -> str:
    s = str(text).strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s[:maxlen]


def _resolution_edges(resolutions: list[float]) -> list[float]:
    """Quartile edges over the resolutions present (harvest conventions §3)."""
    s = pd.Series(sorted(resolutions), dtype="float64")
    q = [s.min(), s.quantile(0.25), s.quantile(0.50), s.quantile(0.75), s.max()]
    # round to 0.01 Å; guarantee strictly increasing so bins are well-defined
    q = [round(float(x), 2) for x in q]
    for i in range(1, len(q)):
        if q[i] <= q[i - 1]:
            q[i] = round(q[i - 1] + 0.01, 2)
    return q


def _res_bin(val: float, edges: list[float]) -> tuple[str, str]:
    """Map a resolution to (bin_id, bin_text) using quartile edges."""
    lo_hi = None
    for i in range(4):
        lo, hi = edges[i], edges[i + 1]
        if (val < hi) or (i == 3 and val <= hi):
            lo_hi = (edges[i], edges[i + 1])
            break
    if lo_hi is None:
        lo_hi = (edges[3], edges[4])
    lo, hi = lo_hi
    bid = f"bin:resolution_{lo:.2f}_{hi:.2f}_a".replace(".", "p")
    txt = f"{lo:.2f}-{hi:.2f} Å"
    return bid, txt


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
_REL = {
    "has_experimental_method": "has experimental method",
    "from_organism": "from organism",
    "contains_ligand": "contains ligand",
    "has_resolution_bin": "has resolution bin",
    "classified_as": "classified as",
}


def _extract(rec: dict) -> dict:
    """Pull the fields we model out of one raw GraphQL entry record."""
    pid = str(rec.get("rcsb_id", "")).strip().upper()
    methods = sorted({m.get("method") for m in (rec.get("exptl") or []) if m.get("method")})
    rc = (rec.get("rcsb_entry_info") or {}).get("resolution_combined")
    res = min(rc) if rc else None
    kw = (rec.get("struct_keywords") or {}).get("pdbx_keywords")
    kw = kw.strip() if kw and kw.strip() else None
    orgs: dict[str, str] = {}
    for pe in (rec.get("polymer_entities") or []):
        for o in (pe.get("rcsb_entity_source_organism") or []):
            tid = o.get("ncbi_taxonomy_id")
            if tid is not None:
                orgs.setdefault(str(int(tid)), o.get("ncbi_scientific_name") or str(int(tid)))
    ligs: dict[str, str] = {}
    for ne in (rec.get("nonpolymer_entities") or []):
        cc = (ne.get("nonpolymer_comp") or {}).get("chem_comp") or {}
        code = cc.get("id")
        if code:
            ligs.setdefault(str(code).strip().upper(), cc.get("name") or str(code).strip().upper())
    return dict(pid=pid, methods=methods, res=res, kw=kw, orgs=orgs, ligs=ligs)


def _build(records: list[dict]) -> pd.DataFrame:
    parsed = [_extract(r) for r in records if r.get("rcsb_id")]
    parsed = [p for p in parsed if p["pid"]]

    # quartile edges over resolutions actually present
    res_vals = [p["res"] for p in parsed if p["res"] is not None]
    edges = _resolution_edges(res_vals)
    print(f"  resolution quartile edges (Å): {edges}  (n={len(res_vals)})")

    rows: list[dict] = []
    for p in parsed:
        pid = p["pid"]
        head_id = f"pdb:{pid.lower()}"
        prov = f"pdb#{pid}"

        def emit(rel, tail_id, tail_text, tail_type):
            rows.append(dict(
                head_id=head_id, relation_id=rel, tail_id=tail_id,
                head_text=pid, relation_text=_REL[rel], tail_text=tail_text,
                head_type="Structure", tail_type=tail_type,
                source_domain="pdb", provenance=prov, year="", doi="",
            ))

        for m in p["methods"]:
            emit("has_experimental_method", f"class:method/{_slug(m)}", m, "Class")
        for tid, tname in p["orgs"].items():
            emit("from_organism", f"taxon:{tid}", tname, "Taxon")
        for code, name in p["ligs"].items():
            emit("contains_ligand", f"lig:{code.lower()}", name, "Ligand")
        if p["res"] is not None:
            bid, btxt = _res_bin(p["res"], edges)
            emit("has_resolution_bin", bid, btxt, "Bin")
        if p["kw"]:
            emit("classified_as", f"class:{_slug(p['kw'])}", p["kw"], "Class")

    return pd.DataFrame(rows)


def _canonicalize_text(triples: pd.DataFrame) -> pd.DataFrame:
    """One canonical text per id (most frequent spelling, lexicographic tie-break)."""
    pairs = pd.concat([
        triples[["head_id", "head_text"]].rename(columns={"head_id": "id", "head_text": "text"}),
        triples[["tail_id", "tail_text"]].rename(columns={"tail_id": "id", "tail_text": "text"}),
    ], ignore_index=True)
    counts = (pairs.groupby(["id", "text"]).size().reset_index(name="n")
              .sort_values(["id", "n", "text"], ascending=[True, False, True]))
    canon = counts.drop_duplicates(subset=["id"], keep="first").set_index("id")["text"].to_dict()
    triples = triples.copy()
    triples["head_text"] = triples["head_id"].map(canon)
    triples["tail_text"] = triples["tail_id"].map(canon)
    return triples


def harvest_pdb() -> None:
    ids = _fetch_entry_ids()
    print(f"  total released entries: {len(ids)}")

    records = _fetch_all_metadata(ids)
    print(f"  metadata records: {len(records)}")

    triples = _build(records)
    triples = _canonicalize_text(triples)
    triples = triples.drop_duplicates(
        subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)

    # Cap: subsample WHOLE structures (never split an entry's edge set) via a
    # deterministic uniform stride over sorted pdb id (spans the whole id range,
    # hence the whole chemistry/time space) if we overshoot 2M.
    if len(triples) > _MAX_TRIPLES:
        avg = len(triples) / triples["head_id"].nunique()
        target = int(_MAX_TRIPLES / avg)
        heads = sorted(triples["head_id"].unique())
        stride = len(heads) / target
        keep = {heads[int(round(i * stride))] for i in range(target)
                if int(round(i * stride)) < len(heads)}
        triples = triples[triples["head_id"].isin(keep)].reset_index(drop=True)
        # trim any residual overshoot off the tail, whole structures only
        if len(triples) > _MAX_TRIPLES:
            counts = triples.groupby("head_id", sort=True).size()
            keep2, running = [], 0
            for h, n in counts.items():
                if running + int(n) > _MAX_TRIPLES:
                    break
                keep2.append(h)
                running += int(n)
            triples = triples[triples["head_id"].isin(set(keep2))].reset_index(drop=True)
        print(f"  capped to {triples['head_id'].nunique()} structures / {len(triples)} triples")

    cols = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
            "tail_text", "head_type", "tail_type", "source_domain",
            "provenance", "year", "doi"]
    triples = triples[cols]
    for c in cols:
        triples[c] = triples[c].astype(str).fillna("")

    assert triples["head_type"].str.len().gt(0).all()
    assert triples["tail_type"].str.len().gt(0).all()
    assert len(triples) <= _MAX_TRIPLES, f"over cap: {len(triples)}"

    heads = triples[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = triples[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = pd.concat([heads, tails], ignore_index=True).drop_duplicates(
        subset=["id"]).sort_values("id").reset_index(drop=True)

    rels = (triples[["relation_id", "relation_text"]]
            .drop_duplicates().sort_values("relation_id").reset_index(drop=True))

    triples.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    n_struct = triples["head_id"].nunique()
    print(f"[pdb] {len(triples)} triples | {n_struct} structures | "
          f"{len(ents)} entities | {len(rels)} relations")
    print("  relations: " + ", ".join(rels["relation_id"].tolist()))
    print("  by relation:\n" + triples["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_pdb()
