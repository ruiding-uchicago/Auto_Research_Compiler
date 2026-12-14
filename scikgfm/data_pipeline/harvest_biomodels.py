"""Phase 0 — biomodels harvest (quantitative systems-biology models, SBML).

Source
------
BioModels Database — the manually curated branch only (BIOMD* identifiers).
    https://www.ebi.ac.uk/biomodels/

Only BIOMD* identifiers are manually curated.  MODEL* / BMID* / non-BIOMD IDs are
auto-generated pathway-derived or non-curated models and are excluded entirely.
This script downloads only the main SBML file for each model (not the auto-generated
BioPAX, Matlab/Octave, SED-ML or other derivatives).

License (VERIFIED — quoted from every curated SBML file's dc:license annotation)
---------------------------------------------------------------------------
    "To the extent possible under law, all copyright and related or neighbouring
    rights to this encoded model have been dedicated to the public domain worldwide.
    Please refer to CC0 Public Domain Dedication for more information."
    http://creativecommons.org/publicdomain/zero/1.0/

Registry license: 'CC0-1.0'.  redistribute=True.

Primary citation
---------------
Tiwari K, et al. (2021) "BioModels: a database of mathematical models of biological
and biomedical systems." Nucleic Acids Res 49(D1): D541–D548.
https://doi.org/10.1093/nar/gkaa1099

Retrieved: 2026-07-22

WHAT THE TRIPLES ENCODE
-----------------------
BioModels stores quantitative kinetic models (ODE models, constraint-based models,
etc.) of biological and biomedical systems.  The STRUCTURAL graph of each model is
encoded:

    model:biomd0000000001  --contains_species-->  species:biomd0000000001_bll
    reaction:biomd0000000001_react0 --has_reactant-->  species:biomd0000000001_b
    reaction:biomd0000000001_react0 --has_product-->   species:biomd0000000001_bl
    reaction:biomd0000000001_react0 --in_model-->      model:biomd0000000001
    param:biomd0000000001_kf_0      --parameterizes--> reaction:biomd0000000001_react0
    model:biomd0000000001           --described_by-->  pub:pubmed_8983160

The parameter→reaction edges are derived by:
  (a) Local parameters inside <kineticLaw><listOfParameters> or
      <kineticLaw><listOfLocalParameters> — linked directly to their reaction.
  (b) Global parameters in the model-level <listOfParameters> — linked to each
      reaction whose <kineticLaw><math> contains a <ci> element referencing the
      parameter id (parsed from MathML after namespace stripping).

Kinetic parameter VALUES are intentionally NOT stored.  Cross-model binning is
physically meaningless (different units, 1096 distinct model contexts).  The graph
captures WHO participates in WHAT and WHICH parameters govern WHICH reactions.

ID prefixes added (not in the harvest conventions standard list):
    model:    SBML model (BioModels curated BIOMD accession)
    species:  SBML species (biochemical entity in a specific model)
    reaction: SBML reaction node
    param:    kinetic parameter / rate constant

No binning needed (no continuous values stored).
No measurement-event reification needed (reactions are already first-class nodes).
Not trajectory data.

Run
---
    python data_pipeline/harvest_biomodels.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import xml.etree.ElementTree as ET

import pandas as pd

# ──────────────────────────────────────────────────────── paths / constants ──
_HERE  = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW    = os.path.join(DATA_ROOT, "raw",       "biomodels")
PROC   = os.path.join(DATA_ROOT, "processed", "biomodels")
KG     = "biomodels"

TRIPLE_CAP  = 2_000_000
SEARCH_BASE = "https://biomodels.org"
DL_BASE     = "https://www.ebi.ac.uk/biomodels"
PAGE_SIZE   = 100          # models per search-API page (API max = 100)
WORKERS     = 3            # parallel download threads (stay under rate limit)
RETRY       = 5
DL_DELAY_S  = 0.4          # per-thread delay between requests

COLS = ["head_id", "relation_id", "tail_id",
        "head_text", "relation_text", "tail_text",
        "head_type", "tail_type", "source_domain", "provenance"]

_WS       = re.compile(r"\s+")
_PUBMED   = re.compile(r'identifiers\.org/pubmed/(\d+)', re.IGNORECASE)

# ──────────────────────────────────────────────────────────────── helpers ──
def _clean(s) -> str:
    return _WS.sub(" ", str(s or "").strip())

def _norm(s: str) -> str:
    """Normalise an SBML local id to a safe, lowercase id body."""
    t = _clean(s).lower()
    t = re.sub(r"[^a-z0-9_\-]", "_", t)
    t = re.sub(r"_+", "_", t).strip("_")
    return t or "x" + hashlib.sha1(s.encode()).hexdigest()[:8]

def _fetch(url: str, is_json: bool = False, timeout: int = 60):
    headers = {"User-Agent": "SciKGFM-BioModels/0.1"}
    if is_json:
        headers["Accept"] = "application/json"
    last_exc: Exception = RuntimeError("no attempts")
    for attempt in range(RETRY):
        try:
            req = Request(url, headers=headers)
            with urlopen(req, timeout=timeout) as r:
                body = r.read()
            return json.loads(body) if is_json else body
        except HTTPError as exc:
            last_exc = exc
            if exc.code == 429:
                wait = 2 ** (attempt + 2)   # 4 s, 8 s, 16 s, …
                time.sleep(wait)
            elif attempt < RETRY - 1:
                time.sleep(1.5 ** attempt)
            else:
                raise RuntimeError(f"GET {url}: {exc}") from exc
        except Exception as exc:
            last_exc = exc
            if attempt < RETRY - 1:
                time.sleep(1.5 ** attempt)
    raise RuntimeError(f"GET {url}: {last_exc}") from last_exc

def _strip_ns(root: ET.Element) -> ET.Element:
    """Remove XML namespace URI from every element tag, in place."""
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


# ──────────────────────────────────────────────── step 1: model id list ──
def _get_model_ids() -> list[str]:
    cache = os.path.join(RAW, "_model_ids.json")
    if os.path.exists(cache):
        with open(cache) as f:
            ids = json.load(f)
        print(f"[biomodels]   {len(ids)} ids loaded from cache", flush=True)
        return ids

    ids: list[str] = []
    offset = 0
    while True:
        url = (f"{SEARCH_BASE}/search"
               f"?query=BIOMD%2A"           # BIOMD* urlencoded
               f"&numResults={PAGE_SIZE}&offset={offset}")
        data  = _fetch(url, is_json=True)
        batch = data.get("models", [])
        for m in batch:
            mid = m.get("id", "")
            if mid.startswith("BIOMD"):
                ids.append(mid)
        print(f"  page offset={offset}: {len(batch)} models received, "
              f"{len(ids)} BIOMD so far", flush=True)
        offset += len(batch)
        if len(batch) < PAGE_SIZE:
            break
        time.sleep(0.1)

    ids = sorted(set(ids))
    os.makedirs(RAW, exist_ok=True)
    with open(cache, "w") as f:
        json.dump(ids, f)
    print(f"[biomodels]   {len(ids)} curated BIOMD ids written to cache", flush=True)
    return ids


# ────────────────────────────────────────────── step 2: download SBML ──
def _download_one(model_id: str) -> tuple[str, str | None]:
    local = os.path.join(RAW, f"{model_id}_url.xml")
    # Skip re-download if cached and non-empty XML
    if os.path.exists(local) and os.path.getsize(local) > 200:
        try:
            with open(local, "rb") as fh:
                head = fh.read(500).lower()
            if b"<sbml" in head:
                return model_id, local
        except OSError:
            pass

    url = f"{DL_BASE}/model/download/{model_id}?filename={model_id}_url.xml"
    try:
        content = _fetch(url, timeout=90)
    except Exception as exc:
        print(f"  WARN {model_id}: download failed — {exc}")
        return model_id, None

    # Verify it is actually SBML (not an HTML error page)
    if b"<sbml" not in content[:800].lower():
        # Try the files API to get the real filename
        try:
            files_info = _fetch(
                f"{DL_BASE}/model/files/{model_id}", is_json=True)
            for f in files_info.get("main", []):
                if f.get("mimeType") == "application/xml":
                    fname = f["name"]
                    content2 = _fetch(
                        f"{DL_BASE}/model/download/{model_id}?filename={fname}",
                        timeout=90)
                    if b"<sbml" in content2[:800].lower():
                        content = content2
                        break
            else:
                return model_id, None
        except Exception:
            return model_id, None

    with open(local, "wb") as out:
        out.write(content)
    time.sleep(DL_DELAY_S)   # polite throttle
    return model_id, local


def _download_all(model_ids: list[str]) -> dict[str, str]:
    downloaded: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futs = {pool.submit(_download_one, mid): mid for mid in model_ids}
        for i, fut in enumerate(as_completed(futs)):
            mid, path = fut.result()
            if path:
                downloaded[mid] = path
            if (i + 1) % 100 == 0 or (i + 1) == len(model_ids):
                print(f"  {i+1}/{len(model_ids)} checked  "
                      f"({len(downloaded)} ok)", flush=True)
    return downloaded


# ───────────────────────────────────────── step 3: parse one SBML model ──
def _parse_model(model_id: str, path: str,
                 entities: dict, raw_edges: list) -> None:
    """Parse one SBML file and extend shared entities + raw_edges."""
    biomd = model_id.lower()
    prov  = f"biomodels#{model_id}"

    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        print(f"  WARN {model_id}: XML parse error — {exc}")
        return

    root = _strip_ns(tree.getroot())

    model_el = root.find(".//model")
    if model_el is None:
        return

    model_name = _clean(model_el.get("name") or model_el.get("id") or model_id)
    model_node = f"model:{biomd}"
    entities.setdefault(model_node, (model_name, "SbmlModel"))

    # ── publications from RDF annotations ──
    raw_txt = ET.tostring(root, encoding="unicode")
    for pmid in sorted(set(_PUBMED.findall(raw_txt))):
        pub_node = f"pub:pubmed_{pmid}"
        entities.setdefault(pub_node, (f"PubMed {pmid}", "Publication"))
        raw_edges.append((model_node, "described_by", "described by",
                          pub_node, prov))

    # ── species ──
    for sp_el in model_el.findall(".//listOfSpecies/species"):
        sid = sp_el.get("id")
        if not sid:
            continue
        sname   = _clean(sp_el.get("name") or sid)
        sp_node = f"species:{biomd}_{_norm(sid)}"
        entities.setdefault(sp_node, (sname, "Species"))
        raw_edges.append((model_node, "contains_species", "contains species",
                          sp_node, prov))

    # ── global parameters (model-level listOfParameters) ──
    # Build a lookup so we can resolve <ci> references in kinetic laws.
    global_params: dict[str, str] = {}   # raw_id -> param_node
    for lop in model_el.findall("listOfParameters"):   # direct child only
        for p_el in lop.findall("parameter"):
            pid = p_el.get("id")
            if not pid:
                continue
            pname      = _clean(p_el.get("name") or pid)
            param_node = f"param:{biomd}_{_norm(pid)}"
            global_params[pid] = param_node
            entities.setdefault(param_node, (pname, "Parameter"))

    # ── reactions ──
    for rxn_el in model_el.findall(".//listOfReactions/reaction"):
        rid = rxn_el.get("id")
        if not rid:
            continue
        rname    = _clean(rxn_el.get("name") or rid)
        rxn_node = f"reaction:{biomd}_{_norm(rid)}"
        entities.setdefault(rxn_node, (rname, "Reaction"))
        raw_edges.append((rxn_node, "in_model", "in model", model_node, prov))

        # reactants
        for sr in rxn_el.findall(".//listOfReactants/speciesReference"):
            sp_ref = sr.get("species")
            if sp_ref:
                sp_node = f"species:{biomd}_{_norm(sp_ref)}"
                if sp_node in entities:
                    raw_edges.append((rxn_node, "has_reactant", "has reactant",
                                      sp_node, prov))

        # products
        for sr in rxn_el.findall(".//listOfProducts/speciesReference"):
            sp_ref = sr.get("species")
            if sp_ref:
                sp_node = f"species:{biomd}_{_norm(sp_ref)}"
                if sp_node in entities:
                    raw_edges.append((rxn_node, "has_product", "has product",
                                      sp_node, prov))

        # kinetic law — local params and global-param CI references
        kl = rxn_el.find(".//kineticLaw")
        if kl is None:
            continue

        # SBML L2 local params: kineticLaw/listOfParameters/parameter
        for lop in kl.findall("listOfParameters"):
            for p_el in lop.findall("parameter"):
                lpid  = p_el.get("id")
                if not lpid:
                    continue
                lpname = _clean(p_el.get("name") or lpid)
                pn = f"param:{biomd}_{_norm(rid)}_{_norm(lpid)}"
                entities.setdefault(pn, (lpname, "Parameter"))
                raw_edges.append((pn, "parameterizes", "parameterizes",
                                  rxn_node, prov))

        # SBML L3 local params: kineticLaw/listOfLocalParameters/localParameter
        for lop in kl.findall("listOfLocalParameters"):
            for p_el in lop.findall("localParameter"):
                lpid  = p_el.get("id")
                if not lpid:
                    continue
                lpname = _clean(p_el.get("name") or lpid)
                pn = f"param:{biomd}_{_norm(rid)}_{_norm(lpid)}"
                entities.setdefault(pn, (lpname, "Parameter"))
                raw_edges.append((pn, "parameterizes", "parameterizes",
                                  rxn_node, prov))

        # Global params referenced in kinetic law MathML via <ci> elements
        ci_seen: set[str] = set()
        for ci_el in kl.iter("ci"):
            if ci_el.text:
                ref = ci_el.text.strip()
                if ref in global_params and ref not in ci_seen:
                    ci_seen.add(ref)
                    raw_edges.append((global_params[ref], "parameterizes",
                                      "parameterizes", rxn_node, prov))


# ───────────────────────────────────────────────────────────── assemble ──
def build() -> dict:
    os.makedirs(RAW,  exist_ok=True)
    os.makedirs(PROC, exist_ok=True)

    # 1. model ids
    print("[biomodels] step 1 — curated model id list …", flush=True)
    model_ids = _get_model_ids()
    print(f"[biomodels]   {len(model_ids)} BIOMD ids to process", flush=True)

    # 2. download
    print("[biomodels] step 2 — downloading SBML files …", flush=True)
    downloaded = _download_all(model_ids)
    print(f"[biomodels]   {len(downloaded)} SBML files available", flush=True)

    # 3. parse
    print("[biomodels] step 3 — parsing SBML …", flush=True)
    entities:  dict[str, tuple[str, str]] = {}
    raw_edges: list[tuple] = []

    for i, (mid, path) in enumerate(sorted(downloaded.items())):
        _parse_model(mid, path, entities, raw_edges)
        if (i + 1) % 200 == 0:
            print(f"  {i+1}/{len(downloaded)} parsed  "
                  f"({len(entities):,} ents, {len(raw_edges):,} edges)", flush=True)
    print(f"[biomodels]   {len(entities):,} entities · "
          f"{len(raw_edges):,} raw edges", flush=True)

    # 4. build DataFrame
    print("[biomodels] step 4 — assembling DataFrame …", flush=True)
    rows = []
    for (h, rel, reltext, t, prov) in raw_edges:
        h_info = entities.get(h)
        t_info = entities.get(t)
        if h_info is None or t_info is None or h == t:
            continue
        rows.append({
            "head_id":       h,
            "relation_id":   rel,
            "tail_id":       t,
            "head_text":     h_info[0],
            "relation_text": reltext,
            "tail_text":     t_info[0],
            "head_type":     h_info[1],
            "tail_type":     t_info[1],
            "source_domain": KG,
            "provenance":    prov,
        })

    df = pd.DataFrame(rows, columns=COLS)
    before = len(df)
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"])
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    print(f"[biomodels]   {before:,} rows → {len(df):,} after dedup / self-loop removal")

    # 5. cap at 2 M
    if len(df) > TRIPLE_CAP:
        key = (df.head_id + "\x1f" + df.relation_id + "\x1f" + df.tail_id
               + "\x1fbiomodels")
        hsh = key.map(lambda s: hashlib.blake2b(s.encode(), digest_size=8).digest())
        order = hsh.argsort(kind="stable")
        df = df.iloc[order[:TRIPLE_CAP]].sort_index().reset_index(drop=True)
        print(f"[biomodels]   deterministically capped to {TRIPLE_CAP:,} triples")

    # 6. side files
    used  = set(df.head_id) | set(df.tail_id)
    ents  = pd.DataFrame(
        [(eid, entities[eid][0], entities[eid][1])
         for eid in sorted(used)],
        columns=["id", "text", "type"])
    rels  = (df[["relation_id", "relation_text"]]
             .drop_duplicates()
             .sort_values("relation_id")
             .reset_index(drop=True))

    # 7. save
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"),  sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    n_t = len(df);  n_e = len(ents);  n_r = len(rels)
    print(f"\n[biomodels] DONE  {n_t:,} triples | {n_e:,} entities | {n_r} relations")
    print("[biomodels] entity type distribution:")
    for etype, cnt in ents["type"].value_counts().items():
        print(f"  {etype}: {cnt:,}")
    print("[biomodels] relation vocabulary + counts:")
    for rel, cnt in df.relation_id.value_counts().items():
        pct = cnt / n_t * 100
        print(f"  {rel:30s} {cnt:>8,}  ({pct:5.1f}%)")

    return dict(n_triples=n_t, n_entities=n_e, n_relations=n_r)


if __name__ == "__main__":
    build()
