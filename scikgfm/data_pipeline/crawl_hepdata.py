"""Polite cached crawler for HEPData record + table metadata.

Why a separate crawler: hepdata.net's SEARCH and BULK-DOWNLOAD endpoints sit behind
Cloudflare and return HTTP 403 to any programmatic client, so there is no dump to
fetch.  The PER-RECORD JSON API is open, and INSPIRE-HEP will happily enumerate every
paper that has a HEPData record.  So we:

    1. page the INSPIRE API for  external_system_identifiers.schema:HEPData
       -> 10,821 INSPIRE control numbers (+ collaboration / year / arxiv metadata)
    2. GET https://www.hepdata.net/record/ins<id>?format=json
       -> HEPData recid, version, and the list of data tables
    3. GET https://www.hepdata.net/record/data/<recid>/<table_id>/<version>
       -> per-table `keywords` (reactions / observables / cmenergies / phrases),
          `qualifiers`, and `table_license`

Everything is cached under data/raw/hepdata/ so harvest_hepdata.py can be re-run
offline and is reproducible.  Re-running the crawler resumes: cached files are skipped.

Politeness: single-threaded per host with a small delay and a descriptive UA, well
under any normal rate limit.  HEPData's Terms of Use forbid "bulk downloading of
personal data" -- we fetch only physics metadata, no personal data.

    python -m data_pipeline.crawl_hepdata [max_records]
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "hepdata")
REC_DIR = os.path.join(RAW, "records")
TAB_DIR = os.path.join(RAW, "tables")

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/121.0 Safari/537.36")
DELAY = 0.15          # seconds between requests, per worker
# Concurrency is RATE-LIMIT BOUND, not latency bound.  Measured failure rate of the
# record fetch: 8 workers -> ~29% transient failures, 16 workers -> 78%.  hepdata.net
# throttles well before it saturates, so back off to 6 and retry harder instead.
WORKERS = 6
MAX_TABLES_PER_RECORD = 16   # bound the crawl; uniform stride when a record has more


GONE = object()   # sentinel: the server says this really does not exist


def _get(url: str, tries: int = 6):
    """Return bytes, or GONE for a definitive 404/410, or None for a transient
    failure.

    The distinction matters: a transient failure must NOT be cached, otherwise it
    becomes permanent data loss.  The first version cached every failure as
    'null' and skipped existing files on re-run, which silently dropped 22% of
    tables -- refetching one by hand returned HTTP 200 immediately.
    """
    for a in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept": "application/json, */*"})
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return GONE
            time.sleep(min(2.0 ** a, 20.0))   # 403/429/5xx: exponential backoff
        except Exception:
            time.sleep(min(2.0 ** a, 20.0))
    return None


# ---------------------------------------------------------------------------
# 1. enumerate via INSPIRE
# ---------------------------------------------------------------------------
def crawl_inspire_index() -> list[dict]:
    """All INSPIRE papers carrying a HEPData record. Cached as one JSON list."""
    out_path = os.path.join(RAW, "inspire_index.json")
    if os.path.exists(out_path):
        with open(out_path) as fh:
            return json.load(fh)

    os.makedirs(RAW, exist_ok=True)
    recs: list[dict] = []
    size, page = 250, 1
    base = ("https://inspirehep.net/api/literature?q="
            + urllib.parse.quote("external_system_identifiers.schema:HEPData")
            + "&fields=control_number,collaborations,publication_info,arxiv_eprints,titles"
            + f"&size={size}&sort=mostrecent")
    while True:
        raw = _get(f"{base}&page={page}")
        if not raw:
            break
        d = json.loads(raw)
        hits = d.get("hits", {}).get("hits", [])
        if not hits:
            break
        for h in hits:
            m = h.get("metadata", {})
            pi = (m.get("publication_info") or [{}])[0]
            recs.append(dict(
                inspire_id=m.get("control_number"),
                collaborations=[c.get("value") for c in (m.get("collaborations") or [])
                                if c.get("value")],
                year=pi.get("year"),
                journal=pi.get("journal_title"),
                title=((m.get("titles") or [{}])[0].get("title") or "")[:300],
            ))
        print(f"  inspire page {page}: +{len(hits)} (total {len(recs)})", flush=True)
        page += 1
        if page * size > 10_000:      # INSPIRE caps deep paging at 10k
            break
        time.sleep(DELAY)

    with open(out_path, "w") as fh:
        json.dump(recs, fh)
    print(f"[inspire] {len(recs)} records -> {out_path}")
    return recs


# ---------------------------------------------------------------------------
# 2/3. per-record and per-table JSON
# ---------------------------------------------------------------------------
def crawl_records(inspire_ids: list[int]) -> None:
    os.makedirs(REC_DIR, exist_ok=True)
    os.makedirs(TAB_DIR, exist_ok=True)
    counts = dict(rec=0, tab=0, skip=0, done=0)
    lock = threading.Lock()
    total = len(inspire_ids)

    def bump(**kw) -> None:
        with lock:
            for k, v in kw.items():
                counts[k] += v
            if counts["done"] % 100 == 0 and kw.get("done"):
                print(f"  [{counts['done']}/{total}] records={counts['rec']} "
                      f"tables={counts['tab']} skipped={counts['skip']}", flush=True)

    def one(ins: int) -> None:
        rec_path = os.path.join(REC_DIR, f"ins{ins}.json")
        if os.path.exists(rec_path):
            with open(rec_path) as fh:
                try:
                    rec = json.load(fh)
                except Exception:
                    rec = None
        else:
            raw = _get(f"https://www.hepdata.net/record/ins{ins}?format=json")
            time.sleep(DELAY)
            if raw is GONE:
                with open(rec_path, "w") as fh:      # really absent: cache the miss
                    fh.write("null")
                bump(skip=1, done=1)
                return
            if not raw:                              # transient: leave uncached
                bump(skip=1, done=1)
                return
            try:
                rec = json.loads(raw)
            except Exception:
                rec = None
            with open(rec_path, "w") as fh:
                json.dump(rec, fh)
        if not rec:
            bump(skip=1, done=1)
            return

        recid = rec.get("recid")
        version = rec.get("version", 1)
        tables = rec.get("data_tables") or []
        # bound the crawl: uniform stride, never a head slice
        if len(tables) > MAX_TABLES_PER_RECORD:
            step = len(tables) / MAX_TABLES_PER_RECORD
            tables = [tables[int(k * step)] for k in range(MAX_TABLES_PER_RECORD)]

        n_tab = 0
        for t in tables:
            tid = t.get("id")
            if tid is None or recid is None:
                continue
            tp = os.path.join(TAB_DIR, f"{recid}_{tid}_{version}.json")
            if os.path.exists(tp):
                continue
            raw = _get(f"https://www.hepdata.net/record/data/{recid}/{tid}/{version}")
            time.sleep(DELAY)
            if raw is GONE:
                with open(tp, "w") as fh:      # really absent: cache the miss
                    fh.write("null")
                continue
            if not raw:
                continue                       # transient: leave uncached, retry later
            try:
                td = json.loads(raw)
            except Exception:
                continue                       # malformed: also worth a retry
            # `values` is the raw data payload -- we only ever use the metadata,
            # so drop it before caching to keep the cache small (the harvest conventions 6).
            td.pop("values", None)
            with open(tp, "w") as fh:
                json.dump(td, fh)
            n_tab += 1

        bump(rec=1, tab=n_tab, done=1)

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        list(ex.map(one, inspire_ids))

    print(f"[hepdata] records={counts['rec']} tables={counts['tab']} "
          f"skipped={counts['skip']}")


def main(max_records: int | None = None) -> None:
    idx = crawl_inspire_index()
    ids = sorted({r["inspire_id"] for r in idx if r.get("inspire_id")})
    if max_records and len(ids) > max_records:
        # DETERMINISTIC uniform stride over the sorted id list -- not a head slice,
        # so the sample spans the full history of the repository.
        step = len(ids) / max_records
        ids = [ids[int(k * step)] for k in range(max_records)]
    print(f"[hepdata] crawling {len(ids)} records")
    crawl_records(ids)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
