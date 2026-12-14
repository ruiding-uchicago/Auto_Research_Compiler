"""Phase 0 — catalysis_hub harvest (surface-catalysis reaction-energy KG).

Source
------
Catalysis-Hub (https://www.catalysis-hub.org), the Stanford/SUNCAT public
surface-reaction-energy database.  Access is via its Relay GraphQL endpoint::

    https://api.catalysis-hub.org/graphql

NB (2026-07): the historical read-only Postgres RDS
(``catalysishub.c8gwuc8jwb7l.us-west-2.rds.amazonaws.com``) is DECOMMISSIONED
(NXDOMAIN), and the ``cathub`` pip client only wraps that dead host + the same
GraphQL root.  The GraphQL app itself is a *flaky* Heroku dyno: most requests
time out (dyno asleep/overloaded) and it caps every page at 200 edges, but a
JSON-body POST that lands returns in <1 s.  We therefore:

  * send ``Content-Type: application/json`` bodies (form-encoded -> HTTP 400),
  * retry every page hard with a short (8 s) per-request timeout,
  * exploit the Relay cursor being ``base64("arrayconnection:<offset>")`` to
    fetch pages at *arbitrary offsets in parallel* (cursor paging is otherwise
    strictly sequential), and
  * cache every raw page under ``data/raw/catalysis_hub/`` and REUSE on retry.

The DB holds >200k reactions across 144 publications.  That is a "whole dump";
per the harvest contract we take a REPRESENTATIVE subset: ``N_PAGES`` pages of
200 reactions spread evenly (``STRIDE``) across offsets 0..(N_PAGES*STRIDE),
i.e. an even ~12.5% stride sample over the first 200k reactions so all 144
publications are represented, then build a typed KG that lands under 200k
triples.

KG schema (entity -> relation -> entity/value)
----------------------------------------------
Per reaction record R on surface S (composition C, facet F), computed with DFT
method M, reported in publication P:

  surf:C_F  -catalyzes->            rxn:<id>            (Surface   -> Reaction)
  rxn:<id>  -has_reaction_energy->  energy_class:<bin>  (Reaction  -> Value)
  rxn:<id>  -computed_with->        method:M            (Reaction  -> Method)
  rxn:<id>  -reported_in->          pub:P               (Reaction  -> Publication)
  rxn:<id>  -has_product_adsorbate->ads:<species>       (Reaction  -> Adsorbate)   [primary '*' product]
  rxn:<id>  -has_activation_energy->actE_class:<bin>     (Reaction  -> Value)       [if present]
  surf:C_F  -has_composition->      cat:C               (Surface   -> Catalyst)    [dedup]
  surf:C_F  -has_facet->            facet:F             (Surface   -> Facet)       [dedup]
  cat:C     -contains_element->     elem:<sym>          (Catalyst  -> Element)     [dedup]

Edges out of the (unique) ``rxn`` node scale with #reactions; edges out of
surface/catalyst/element/facet/method/pub deduplicate heavily.

provenance = "catalysis_hub#reaction:<dbid>"; year/doi filled from the
publications table by pubId (never fabricated -> "" when the pub row lacks it).

Run
---
    export PATH=".venv/bin:$PATH"
    python data_pipeline/harvest_catalysis_hub.py            # fetch (resumable) + build
    python data_pipeline/harvest_catalysis_hub.py --build    # build only from cache
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import requests

# ---------------------------------------------------------------------------
# Paths / constants
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "catalysis_hub")
PROC = os.path.join(DATA_ROOT, "processed", "catalysis_hub")
PAGES_DIR = os.path.join(RAW, "reactions")
PUB_CACHE = os.path.join(RAW, "publications.json")

ROOT = "https://api.catalysis-hub.org/graphql"
HEADERS = {"Content-Type": "application/json"}

PAGE = 200            # server hard-caps first: N at 200
N_PAGES = 125         # 125 * 200 = 25_000 reactions
STRIDE = 1600         # even stride sample over offsets 0..198_400 (known-alive)
OFFSETS = [i * STRIDE for i in range(N_PAGES)]

SOURCE_DOMAIN = "catalysis_hub"

REACTION_FIELDS = (
    "id Equation reactionEnergy activationEnergy chemicalComposition "
    "surfaceComposition facet reactants products dftCode dftFunctional pubId"
)


# ---------------------------------------------------------------------------
# GraphQL helpers
# ---------------------------------------------------------------------------
def _cursor(offset: int) -> str:
    """Relay cursor for the edge *at* ``offset`` (0-based)."""
    return base64.b64encode(b"arrayconnection:%d" % offset).decode()


def _post(query: str, budget: float = 240.0, to: float = 8.0):
    """Retry a GraphQL POST until it lands or ``budget`` seconds elapse."""
    end = time.time() + budget
    while time.time() < end:
        try:
            r = requests.post(ROOT, json={"query": query}, headers=HEADERS, timeout=to)
            if r.status_code == 200:
                j = r.json()
                if j.get("data") is not None:
                    return j["data"]
        except Exception:
            pass
        time.sleep(0.3)
    return None


# ---------------------------------------------------------------------------
# Fetch: publications (144 rows) + reaction pages (cached, resumable, parallel)
# ---------------------------------------------------------------------------
def fetch_publications() -> list[dict]:
    if os.path.exists(PUB_CACHE):
        with open(PUB_CACHE) as f:
            return json.load(f)
    q = ("{publications(first:1000){edges{node{"
         "pubId title doi year authors journal}}}}")
    data = _post(q, budget=300)
    if data is None:
        raise RuntimeError("publications query never landed")
    pubs = [e["node"] for e in data["publications"]["edges"]]
    with open(PUB_CACHE, "w") as f:
        json.dump(pubs, f)
    print(f"[fetch] publications: {len(pubs)} rows -> {PUB_CACHE}")
    return pubs


def _page_path(offset: int) -> str:
    return os.path.join(PAGES_DIR, f"page_{offset:07d}.json")


def fetch_one_page(offset: int) -> tuple[int, int]:
    """Fetch+cache the 200-reaction page starting at ``offset``. Resumable."""
    path = _page_path(offset)
    if os.path.exists(path) and os.path.getsize(path) > 2:
        with open(path) as f:
            return offset, len(json.load(f))
    after = _cursor(offset - 1) if offset > 0 else None
    after_arg = f',after:"{after}"' if after else ""
    q = ("{reactions(first:%d%s){edges{node{%s}}}}"
         % (PAGE, after_arg, REACTION_FIELDS))
    data = _post(q, budget=240)
    if data is None:
        return offset, -1
    nodes = [e["node"] for e in data["reactions"]["edges"]]
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(nodes, f)
    os.replace(tmp, path)
    return offset, len(nodes)


def fetch_all_pages(workers: int = 10) -> None:
    os.makedirs(PAGES_DIR, exist_ok=True)
    todo = [o for o in OFFSETS
            if not (os.path.exists(_page_path(o)) and os.path.getsize(_page_path(o)) > 2)]
    print(f"[fetch] pages: {len(OFFSETS) - len(todo)}/{len(OFFSETS)} cached; "
          f"fetching {len(todo)} with {workers} workers")
    rounds = 0
    while todo and rounds < 40:
        rounds += 1
        failed: list[int] = []
        done = 0
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(fetch_one_page, o): o for o in todo}
            for fut in as_completed(futs):
                off, n = fut.result()
                if n < 0:
                    failed.append(off)
                else:
                    done += 1
        print(f"[fetch] round {rounds}: +{done} ok, {len(failed)} still failing")
        todo = failed
    if todo:
        print(f"[fetch] WARNING: {len(todo)} pages never landed: {todo[:10]}...")


# ---------------------------------------------------------------------------
# Normalisation helpers
# ---------------------------------------------------------------------------
def _norm(text: str) -> str:
    """Lowercase, collapse whitespace/odd chars to build an id slug."""
    t = (text or "").strip().lower()
    t = re.sub(r"\s+", "_", t)
    t = re.sub(r"[^a-z0-9._+()/\-]", "", t)
    return t


_ELEM_RE = re.compile(r"([A-Z][a-z]?)")


def _elements(composition: str) -> list[str]:
    """Element symbols from a formula like 'Pt16' or 'CoO2' or 'Fe3O4'."""
    if not composition:
        return []
    out, seen = [], set()
    for sym in _ELEM_RE.findall(composition):
        if sym not in seen:
            seen.add(sym)
            out.append(sym)
    return out


def _bin_energy(ev: float) -> str:
    """Readable class for a reaction energy in eV."""
    if ev is None:
        return None
    if ev <= -2.0:
        return "very-exothermic"
    if ev <= -0.5:
        return "exothermic"
    if ev < 0.5:
        return "near-thermoneutral"
    if ev < 2.0:
        return "endothermic"
    return "very-endothermic"


def _bin_activation(ev: float) -> str:
    if ev is None:
        return None
    if ev < 0.5:
        return "low-barrier"
    if ev < 1.5:
        return "moderate-barrier"
    return "high-barrier"


def _primary_adsorbate(products_json: str) -> str | None:
    """First adsorbed ('star') species in the products mapping, cleaned."""
    if not products_json:
        return None
    try:
        prods = json.loads(products_json)
    except Exception:
        return None
    if isinstance(prods, dict):
        keys = list(prods.keys())
    elif isinstance(prods, list):
        keys = [str(k) for k in prods]
    else:
        return None
    for k in keys:
        if "star" in k:
            sp = k.replace("star", "").strip()
            if sp:
                return sp
    return None


# ---------------------------------------------------------------------------
# Build KG
# ---------------------------------------------------------------------------
def _iter_reactions():
    for offset in OFFSETS:
        path = _page_path(offset)
        if not (os.path.exists(path) and os.path.getsize(path) > 2):
            continue
        with open(path) as f:
            for node in json.load(f):
                yield node


def build() -> dict:
    pubs = fetch_publications()
    pub_by_id = {p["pubId"]: p for p in pubs}

    rows: list[dict] = []
    seen_edge: set[tuple] = set()          # dedup (h,r,t)
    seen_react: set[str] = set()           # dedup reaction db-ids

    def add(h_id, r_id, t_id, h_txt, r_txt, t_txt, h_ty, t_ty, prov, year, doi):
        key = (h_id, r_id, t_id)
        if key in seen_edge:
            return
        seen_edge.add(key)
        rows.append(dict(
            head_id=h_id, relation_id=r_id, tail_id=t_id,
            head_text=h_txt, relation_text=r_txt, tail_text=t_txt,
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov,
            year=year, doi=doi,
        ))

    n_react = 0
    for node in _iter_reactions():
        gid = node.get("id") or ""
        # decode base64 "Reaction:<dbid>" -> stable numeric id
        try:
            dbid = base64.b64decode(gid).decode().split(":")[-1]
        except Exception:
            dbid = gid
        if not dbid or dbid in seen_react:
            continue
        seen_react.add(dbid)

        sc = (node.get("surfaceComposition") or "").strip()
        cc = (node.get("chemicalComposition") or "").strip()
        facet = (node.get("facet") or "").strip()
        comp = sc or cc
        if not comp:
            continue
        n_react += 1

        pub_id = node.get("pubId") or ""
        pub = pub_by_id.get(pub_id, {})
        doi = (pub.get("doi") or "") or ""
        yr = pub.get("year")
        year = str(yr) if yr not in (None, "", "None") else ""
        prov = f"catalysis_hub#reaction:{dbid}"

        # --- surface entity ---
        surf_slug = _norm(comp + ("_" + facet if facet else ""))
        surf_id = f"surf:{surf_slug}"
        surf_txt = f"{comp}({facet})" if facet else f"{comp} surface"

        # --- reaction entity ---
        rxn_id = f"rxn:{dbid}"
        eq = (node.get("Equation") or "").strip()
        rxn_txt = eq if eq else f"reaction {dbid}"

        # 1. surface catalyzes reaction
        add(surf_id, "catalyzes", rxn_id, surf_txt, "catalyzes", rxn_txt,
            "Surface", "Reaction", prov, year, doi)

        # 2. reaction energy -> class value
        ecls = _bin_energy(node.get("reactionEnergy"))
        if ecls:
            add(rxn_id, "has_reaction_energy", f"energy_class:{ecls}",
                rxn_txt, "has reaction energy", ecls,
                "Reaction", "Value", prov, year, doi)

        # 3. activation energy -> class value (if present)
        acls = _bin_activation(node.get("activationEnergy"))
        if acls:
            add(rxn_id, "has_activation_energy", f"actE_class:{acls}",
                rxn_txt, "has activation energy", acls,
                "Reaction", "Value", prov, year, doi)

        # 4. computed with DFT method
        func = (node.get("dftFunctional") or "").strip()
        if func:
            add(rxn_id, "computed_with", f"method:{_norm(func)}",
                rxn_txt, "computed with", func,
                "Reaction", "Method", prov, year, doi)

        # 5. reported in publication
        if pub_id:
            ptxt = pub.get("title") or pub_id
            add(rxn_id, "reported_in", f"pub:{_norm(pub_id)}",
                rxn_txt, "reported in", ptxt,
                "Reaction", "Publication", prov, year, doi)

        # 6. primary product adsorbate
        ads = _primary_adsorbate(node.get("products"))
        if ads:
            add(rxn_id, "has_product_adsorbate", f"ads:{_norm(ads)}",
                rxn_txt, "has product adsorbate", ads,
                "Reaction", "Adsorbate", prov, year, doi)

        # 7. surface composition -> catalyst material  (dedups)
        cat_id = f"cat:{_norm(comp)}"
        add(surf_id, "has_composition", cat_id, surf_txt, "has composition", comp,
            "Surface", "Catalyst", prov, year, doi)

        # 8. surface -> facet (dedups)
        if facet:
            add(surf_id, "has_facet", f"facet:{_norm(facet)}",
                surf_txt, "has facet", facet,
                "Surface", "Facet", prov, year, doi)

        # 9. catalyst -> element (dedups)
        for sym in _elements(comp):
            add(cat_id, "contains_element", f"elem:{sym.lower()}",
                comp, "contains element", sym,
                "Catalyst", "Element", prov, year, doi)

    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi",
    ])

    # --- entities.tsv (unique) ---
    ent = {}
    for _, r in df.iterrows():
        ent[r.head_id] = (r.head_text, r.head_type)
        ent[r.tail_id] = (r.tail_text, r.tail_type)
    ent_df = pd.DataFrame(
        [(k, v[0], v[1]) for k, v in ent.items()],
        columns=["id", "text", "type"],
    ).sort_values("id")

    # --- relations.tsv (unique) ---
    rel_df = (df[["relation_id", "relation_text"]]
              .drop_duplicates().sort_values("relation_id"))

    os.makedirs(PROC, exist_ok=True)
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ent_df.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rel_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    stats = dict(
        n_reactions=n_react,
        n_triples=len(df),
        n_entities=len(ent_df),
        n_relations=len(rel_df),
        year_filled=int((df["year"].str.len() > 0).sum()),
        doi_filled=int((df["doi"].str.len() > 0).sum()),
    )
    print("[build]", stats)
    print("[build] entity types:", ent_df["type"].value_counts().to_dict())
    print("[build] relations:", rel_df["relation_id"].tolist())
    return stats


# ---------------------------------------------------------------------------
def main() -> None:
    build_only = "--build" in sys.argv
    os.makedirs(RAW, exist_ok=True)
    if not build_only:
        fetch_publications()
        fetch_all_pages()
    build()


if __name__ == "__main__":
    main()
