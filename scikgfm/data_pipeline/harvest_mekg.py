"""Phase 0.5 provenance harvest — mekg (Materials Experiment KG).

Provenance sources (from mps_eighth.sql pg_dump COPY blocks):
  • year  : process.timestamp  (YYYY-MM-DD HH:MM:SS)
            For sample edges, sample_id -> sample_process.process_id -> process.timestamp
            For process edges, process.id -> process.timestamp directly
  • doi   : collection.doi  (10.25989/... data-repository DOIs from echemportal.org)
            Linked via:  sample_id -> collection__sample.collection_id -> collection.doi
            For process edges: process_id -> sample_process (any sample) -> collection__sample -> collection.doi

All four tables are already read by mekg.py; this script replicates the same
streaming COPY-block parser for the extra columns.

Run:
  python data_pipeline/harvest_mekg.py
"""
from __future__ import annotations

import os
import re

import pandas as pd

from data_pipeline.harvest_provenance import PROC, RAW, _rewrite

SQL = os.path.join(RAW, "mekg", "mps_eighth.sql")
NULL = "\\N"

_WANT = {
    "public_release.process",
    "public_release.collection",
    "public_release.collection__sample",
    "public_release.sample_process",
}


def _build_maps() -> tuple[dict, dict, dict, dict]:
    """Stream the SQL dump once; return four provenance maps.

    Returns
    -------
    proc_ts   : process_uuid  -> year string (from process.timestamp)
    col_doi   : collection_uuid -> doi string
    colsamp   : sample_uuid   -> collection_uuid (first collection seen)
    samp_proc : sample_uuid   -> process_uuid    (first process seen)
    """
    proc_ts: dict[str, str] = {}
    col_doi: dict[str, str] = {}
    colsamp: dict[str, str] = {}
    samp_proc: dict[str, str] = {}

    cur = None
    idx: dict[str, int] = {}

    with open(SQL, errors="replace") as fh:
        for line in fh:
            if cur is None:
                m = re.match(r"COPY (\S+) \(([^)]*)\) FROM stdin;", line)
                if m and m.group(1) in _WANT:
                    cur = m.group(1)
                    cols = [c.strip().strip('"') for c in m.group(2).split(",")]
                    idx = {c: i for i, c in enumerate(cols)}
                continue
            if line.startswith("\\."):
                cur = None
                continue
            row = line.rstrip("\n").split("\t")
            try:
                if cur == "public_release.process":
                    pid = row[idx["id"]]
                    ts = row[idx["timestamp"]]
                    if ts and ts != NULL:
                        m2 = re.match(r"(\d{4})", ts)
                        if m2:
                            proc_ts[pid] = m2.group(1)

                elif cur == "public_release.collection":
                    cid = row[idx["id"]]
                    doi = row[idx["doi"]]
                    if doi and doi != NULL:
                        col_doi[cid] = doi

                elif cur == "public_release.collection__sample":
                    sid = row[idx["sample_id"]]
                    cid = row[idx["collection_id"]]
                    if sid not in colsamp:
                        colsamp[sid] = cid

                elif cur == "public_release.sample_process":
                    sid = row[idx["sample_id"]]
                    pid = row[idx["process_id"]]
                    if sid not in samp_proc:
                        samp_proc[sid] = pid

            except (IndexError, KeyError):
                continue

    return proc_ts, col_doi, colsamp, samp_proc


def harvest_mekg() -> None:
    name = "mekg"
    df = pd.read_parquet(os.path.join(PROC, name, "triples.parquet"))
    n0 = len(df)

    print(f"[mekg] loading {n0:,} triples …", flush=True)
    print("[mekg] streaming SQL dump for provenance …", flush=True)

    proc_ts, col_doi, colsamp, samp_proc = _build_maps()

    # Build process_id -> collection_id (via any linked sample)
    proc_to_coll: dict[str, str] = {}
    for sid, pid in samp_proc.items():
        cid = colsamp.get(sid)
        if cid and pid not in proc_to_coll:
            proc_to_coll[pid] = cid

    # --- assign year & doi per edge ---
    year_col: list[str] = []
    doi_col: list[str] = []

    for hid in df["head_id"]:
        if hid.startswith("process:"):
            pid = hid[len("process:"):]
            year_col.append(proc_ts.get(pid, ""))
            doi_col.append(col_doi.get(proc_to_coll.get(pid, ""), ""))
        elif hid.startswith("sample:"):
            sid = hid[len("sample:"):]
            pid = samp_proc.get(sid, "")
            year_col.append(proc_ts.get(pid, ""))
            doi_col.append(col_doi.get(colsamp.get(sid, ""), ""))
        else:
            year_col.append("")
            doi_col.append("")

    df["year"] = year_col
    df["doi"] = doi_col

    # Sanity: row count must not change
    assert len(df) == n0, f"row count changed {n0} -> {len(df)}"

    # --- report span ---
    years = sorted(set(y for y in year_col if y))
    span = f"{years[0]}–{years[-1]}" if years else "n/a"
    yr_pct = 100 * sum(1 for y in year_col if y) / max(1, n0)
    doi_pct = 100 * sum(1 for d in doi_col if d) / max(1, n0)
    print(f"[mekg] year {yr_pct:.0f}% | doi {doi_pct:.0f}% | span {span}", flush=True)

    _rewrite(name, df)


if __name__ == "__main__":
    harvest_mekg()
