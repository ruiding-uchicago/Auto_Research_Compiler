"""Phase 1.5 text backfill for pubchem (PubChemRDF slice).

Entity-text sources (LOCAL only or small targeted external fetch):
  - Pathway names  : dcterms:title in data/raw/pubchem/pc_pathway.ttl.gz  [LOCAL]
  - Gene symbols   : the non-GID gene IDs are already human-readable symbols  [INTRINSIC]
  - Gene GIDs      : NCBI eUtils esummary, batched 200 at a time            [EXTERNAL, <50k]
  - Disease names  : PubChem PUG-View /rest/pug_view/data/disease/{id}/JSON  [EXTERNAL, <10k]
                     Uses 10 concurrent workers; each request ~0.8s RTT.
  - Protein names  : UniProt REST /uniprotkb/accessions batch               [EXTERNAL, <30k]
  - Compound names : NOT fetched (14.2M CIDs — well above 50k budget)

Constraints: additive only; triple count must not change; no fabrication.
Cache written to data/raw/_provenance_cache/pubchem_entity_names.json.
"""
from __future__ import annotations

import gzip
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

# ── path resolution ──────────────────────────────────────────────────────────
_SCRIPT = Path(__file__).resolve()
_ROOT = _SCRIPT.parent.parent  # module root (the directory that holds data_pipeline/)
sys.path.insert(0, str(_ROOT))
_DATA = Path(os.environ.get("SCIKGFM_DATA") or (_ROOT / "data"))

from data_pipeline.schema import write_processed  # noqa: E402

# ── constants ─────────────────────────────────────────────────────────────────
RAW_DIR = _DATA / "raw" / "pubchem"
PROCESSED_DIR = _DATA / "processed" / "pubchem"
CACHE_DIR = _DATA / "raw" / "_provenance_cache"
CACHE_FILE = CACHE_DIR / "pubchem_entity_names.json"

NCBI_BATCH = 200        # eUtils supports up to 500 IDs; stay conservative
UNIPROT_BATCH = 100
DISEASE_WORKERS = 5     # PUG-View is per-record; 5 workers + 0.2s sleep avoids 503s, ~17min total
DISEASE_SAVE_EVERY = 500  # save cache after every N disease fetches

SLEEP_S = 0.05  # additional inter-request sleep between batches (not disease — uses workers)


# ── helpers ──────────────────────────────────────────────────────────────────

def _load_cache() -> dict:
    if CACHE_FILE.exists():
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_cache(cache: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def _fetch_url(url: str, timeout: int = 20) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "KGFM-backfill/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception as e:
        print(f"  [WARN] fetch failed {url[:80]}: {e}", file=sys.stderr)
        return None


# ── 1. Pathway names from local TTL ──────────────────────────────────────────

def load_pathway_titles(raw_dir: Path) -> dict:
    """Parse dcterms:title from pc_pathway.ttl.gz -> {pathway:PWID...: title}."""
    path = raw_dir / "pc_pathway.ttl.gz"
    if not path.exists():
        print("[WARN] pc_pathway.ttl.gz not found", file=sys.stderr)
        return {}
    pattern = re.compile(r'^pathway:(PWID\d+)\tdcterms:title\t"(.+?)"')
    titles: dict = {}
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            m = pattern.match(line)
            if m:
                titles["pathway:" + m.group(1)] = m.group(2)
    print(f"[LOCAL] Pathway titles: {len(titles)}", flush=True)
    return titles


# ── 2. Gene symbol names (intrinsic — symbols ARE the text) ──────────────────

def gene_symbol_map(entity_ids: list[str]) -> dict:
    """For gene:hsp90aa1 style IDs, use the symbol itself as text."""
    result = {}
    for eid in entity_ids:
        local = eid.removeprefix("gene:")
        # non-GID IDs are gene symbols; convert to readable form
        if not re.match(r"^GID\d+$", local):
            # gene symbols: lower-cased gene symbols — keep as-is but that IS the name
            result[eid] = local
    return result


# ── 3. NCBI eUtils gene summaries ────────────────────────────────────────────

def fetch_gene_names(gid_entities: list[str], cache: dict) -> dict:
    """Fetch gene description strings from NCBI eUtils for GID<num> entities."""
    cache_ns = "ncbi_gene"
    if cache_ns not in cache:
        cache[cache_ns] = {}
    gene_cache: dict = cache[cache_ns]

    # numeric IDs needed
    to_fetch = []
    for eid in gid_entities:
        local = eid.removeprefix("gene:")
        if local.startswith("GID"):
            num = local[3:]
            if num not in gene_cache:
                to_fetch.append(num)

    print(f"[NCBI] Gene GIDs to fetch: {len(to_fetch)} (cached: {len(gene_cache)})", flush=True)

    for i in range(0, len(to_fetch), NCBI_BATCH):
        batch = to_fetch[i: i + NCBI_BATCH]
        ids_str = ",".join(batch)
        url = (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
            f"?db=gene&id={ids_str}&retmode=json"
        )
        raw = _fetch_url(url)
        if raw is None:
            continue
        try:
            d = json.loads(raw)
        except json.JSONDecodeError:
            continue
        res = d.get("result", {})
        for uid in res.get("uids", []):
            r_obj = res.get(str(uid), {})
            name = r_obj.get("description", "") or r_obj.get("name", "")
            gene_cache[str(uid)] = name
        if i % (NCBI_BATCH * 10) == 0 and i > 0:
            print(f"  [NCBI] progress {i}/{len(to_fetch)}", flush=True)
            _save_cache(cache)
        time.sleep(SLEEP_S)

    _save_cache(cache)

    result = {}
    for eid in gid_entities:
        local = eid.removeprefix("gene:")
        if local.startswith("GID"):
            num = local[3:]
            name = gene_cache.get(num, "")
            if name:
                result[eid] = name
    return result


# ── 4. PubChem disease names ─────────────────────────────────────────────────

def _fetch_disease_one(num: str) -> tuple[str, str]:
    """Fetch a single disease name from PubChem PUG-View. Returns (num, title)."""
    url = (
        "https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/disease"
        f"/{num}/JSON"
    )
    time.sleep(0.2)  # stagger to avoid 503 ServerBusy; 5 workers × 0.2s = ~1 req/s total
    raw = _fetch_url(url)
    if raw is None:
        return num, ""
    try:
        d = json.loads(raw)
    except json.JSONDecodeError:
        return num, ""
    return num, d.get("Record", {}).get("RecordTitle", "")


def fetch_disease_names(disease_entities: list[str], cache: dict) -> dict:
    """Fetch disease RecordTitle from PubChem PUG-View for DZID<num> entities.

    Uses ThreadPoolExecutor with DISEASE_WORKERS concurrent requests to reduce
    wall-clock time from ~68 min (serial) to ~10 min (10 workers).
    """
    cache_ns = "pubchem_disease"
    if cache_ns not in cache:
        cache[cache_ns] = {}
    dis_cache: dict = cache[cache_ns]

    to_fetch = []
    for eid in disease_entities:
        local = eid.removeprefix("disease:")
        if local.startswith("DZID"):
            num = local[4:]
            if num not in dis_cache:
                to_fetch.append(num)

    print(f"[PubChem] Disease IDs to fetch: {len(to_fetch)} (cached: {len(dis_cache)})", flush=True)

    done = 0
    with ThreadPoolExecutor(max_workers=DISEASE_WORKERS) as ex:
        futs = {ex.submit(_fetch_disease_one, num): num for num in to_fetch}
        for fut in as_completed(futs):
            num, title = fut.result()
            dis_cache[num] = title
            done += 1
            if done % DISEASE_SAVE_EVERY == 0:
                print(f"  [PubChem disease] progress {done}/{len(to_fetch)}", flush=True)
                _save_cache(cache)

    _save_cache(cache)

    result = {}
    for eid in disease_entities:
        local = eid.removeprefix("disease:")
        if local.startswith("DZID"):
            num = local[4:]
            name = dis_cache.get(num, "")
            if name:
                result[eid] = name
    return result


# ── 5. UniProt protein names ─────────────────────────────────────────────────

def fetch_protein_names(protein_entities: list[str], cache: dict) -> dict:
    """Fetch recommended protein names from UniProt REST API."""
    cache_ns = "uniprot_protein"
    if cache_ns not in cache:
        cache[cache_ns] = {}
    prot_cache: dict = cache[cache_ns]

    # protein IDs are protein:ACC<accession>
    to_fetch = []
    for eid in protein_entities:
        local = eid.removeprefix("protein:")
        if local.startswith("ACC"):
            acc = local[3:]  # strip "ACC" prefix
            if acc not in prot_cache:
                to_fetch.append(acc)

    print(f"[UniProt] Proteins to fetch: {len(to_fetch)} (cached: {len(prot_cache)})", flush=True)

    for i in range(0, len(to_fetch), UNIPROT_BATCH):
        batch = to_fetch[i: i + UNIPROT_BATCH]
        ids_str = ",".join(batch)
        url = (
            "https://rest.uniprot.org/uniprotkb/accessions"
            f"?accessions={ids_str}&fields=accession,protein_name&format=json"
        )
        raw = _fetch_url(url, timeout=30)
        if raw is None:
            continue
        try:
            d = json.loads(raw)
        except json.JSONDecodeError:
            continue
        for entry in d.get("results", []):
            acc = entry.get("primaryAccession", "")
            name = ""
            pd_obj = entry.get("proteinDescription", {})
            rn = pd_obj.get("recommendedName", {})
            name = rn.get("fullName", {}).get("value", "")
            if not name:
                subs = pd_obj.get("submissionNames", [])
                if subs:
                    name = subs[0].get("fullName", {}).get("value", "")
            prot_cache[acc] = name
        if i % (UNIPROT_BATCH * 10) == 0 and i > 0:
            print(f"  [UniProt] progress {i}/{len(to_fetch)}", flush=True)
            _save_cache(cache)
        time.sleep(SLEEP_S)

    _save_cache(cache)

    result = {}
    for eid in protein_entities:
        local = eid.removeprefix("protein:")
        if local.startswith("ACC"):
            acc = local[3:]
            name = prot_cache.get(acc, "")
            if name:
                result[eid] = name
    return result


# ── main ─────────────────────────────────────────────────────────────────────

def main():
    parquet_path = PROCESSED_DIR / "triples.parquet"
    print(f"Loading {parquet_path} ...", flush=True)
    df = pd.read_parquet(parquet_path)
    n_orig = len(df)
    print(f"  Rows: {n_orig:,}", flush=True)

    # Collect all unique entities grouped by type
    heads = df[["head_id", "head_type"]].rename(columns={"head_id": "id", "head_type": "type"})
    tails = df[["tail_id", "tail_type"]].rename(columns={"tail_id": "id", "tail_type": "type"})
    ents = pd.concat([heads, tails]).drop_duplicates(subset=["id"])
    type_to_ids: dict[str, list[str]] = {
        t: grp["id"].tolist() for t, grp in ents.groupby("type")
    }

    print("\nEntity counts:", flush=True)
    for t, ids in sorted(type_to_ids.items()):
        print(f"  {t}: {len(ids):,}", flush=True)

    # ── build name lookup ────────────────────────────────────────────────────
    name_map: dict[str, str] = {}

    # 1. Pathways (local)
    pw_titles = load_pathway_titles(RAW_DIR)
    for eid in type_to_ids.get("Pathway", []):
        if eid in pw_titles:
            name_map[eid] = pw_titles[eid]

    # 2. Gene symbols (intrinsic — symbol IS the readable name)
    sym_map = gene_symbol_map(type_to_ids.get("Gene", []))
    name_map.update(sym_map)
    print(f"[INTRINSIC] Gene symbols used as text: {len(sym_map)}", flush=True)

    # 3. Gene GIDs (external: NCBI)
    cache = _load_cache()
    gid_map = fetch_gene_names(type_to_ids.get("Gene", []), cache)
    name_map.update(gid_map)
    print(f"[NCBI] Gene names resolved: {len(gid_map)}", flush=True)

    # 4. Disease names (external: PubChem PUG-View)
    dis_map = fetch_disease_names(type_to_ids.get("Disease", []), cache)
    name_map.update(dis_map)
    print(f"[PubChem] Disease names resolved: {len(dis_map)}", flush=True)

    # 5. Protein names (external: UniProt)
    prot_map = fetch_protein_names(type_to_ids.get("Protein", []), cache)
    name_map.update(prot_map)
    print(f"[UniProt] Protein names resolved: {len(prot_map)}", flush=True)

    # 6. Compounds: skipped (14.2M CIDs >> 50k budget; no local name file)
    print(f"[SKIP] Compound names: {len(type_to_ids.get('Compound', [])):,} CIDs — above 50k budget; skipping", flush=True)

    print(f"\nTotal name_map entries: {len(name_map):,}", flush=True)

    # ── apply to dataframe (additive only) ───────────────────────────────────
    df["head_text"] = df["head_text"].fillna("").astype(str)
    df["tail_text"] = df["tail_text"].fillna("").astype(str)

    # Only fill where currently empty
    head_missing = df["head_text"] == ""
    tail_missing = df["tail_text"] == ""

    filled_head = df.loc[head_missing, "head_id"].map(name_map).fillna("").astype(str)
    filled_tail = df.loc[tail_missing, "tail_id"].map(name_map).fillna("").astype(str)

    df.loc[head_missing, "head_text"] = filled_head.values
    df.loc[tail_missing, "tail_text"] = filled_tail.values

    # Verify triple count unchanged
    assert len(df) == n_orig, f"Triple count changed! {n_orig} -> {len(df)}"

    # ── coverage report ──────────────────────────────────────────────────────
    # Per-entity coverage (unique entities that now have text)
    heads2 = df[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"}
    )
    tails2 = df[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}
    )
    ents2 = pd.concat([heads2, tails2]).drop_duplicates(subset=["id"])
    n_total_ents = len(ents2)
    n_with_text = (ents2["text"].fillna("") != "").sum()
    coverage_pct = 100.0 * n_with_text / n_total_ents if n_total_ents else 0.0

    print(f"\n=== Coverage ===", flush=True)
    print(f"Unique entities total   : {n_total_ents:,}", flush=True)
    print(f"Entities with text      : {n_with_text:,}", flush=True)
    print(f"Entity text coverage    : {coverage_pct:.2f}%", flush=True)

    # Per-type breakdown
    print("\nPer-type coverage:", flush=True)
    for t, grp in ents2.groupby("type"):
        n = len(grp)
        nt = (grp["text"].fillna("") != "").sum()
        print(f"  {t:12s}: {nt:,}/{n:,} ({100*nt/n:.1f}%)", flush=True)

    # Triple-level coverage (triples where both head and tail have text)
    head_has = df["head_text"].fillna("") != ""
    tail_has = df["tail_text"].fillna("") != ""
    both_has = (head_has & tail_has).sum()
    either_has = (head_has | tail_has).sum()
    print(f"\nTriple-level coverage:", flush=True)
    print(f"  Both head+tail have text : {both_has:,}/{n_orig:,} ({100*both_has/n_orig:.2f}%)", flush=True)
    print(f"  At least one side         : {either_has:,}/{n_orig:,} ({100*either_has/n_orig:.2f}%)", flush=True)

    # ── write processed ───────────────────────────────────────────────────────
    print(f"\nWriting to {PROCESSED_DIR} ...", flush=True)
    counts = write_processed(df, str(PROCESSED_DIR))
    assert counts["n_triples"] == n_orig, (
        f"write_processed deduplication changed count: {n_orig} -> {counts['n_triples']}"
    )
    print(f"write_processed counts: {counts}", flush=True)
    print("\nDone. n_triples unchanged:", counts["n_triples"], flush=True)
    print(f"\nFINAL: text_coverage (entity-level) = {coverage_pct:.2f}%", flush=True)


if __name__ == "__main__":
    main()
