"""MEKG (Materials Experiment KG, RSC Digital Discovery 2023) — experimental
workflow / provenance (NEAR). Reconstructed from the Materials Provenance Store
1/8 SQL subset (mps_eighth.sql) by streaming its pg_dump COPY blocks — avoids the
5.5GB Neo4j dump entirely.

Edges: sample -[sample_<rel>_process]-> process, sample -derived_from-> parent,
process -uses_machine-> machine, process -has_technique/has_process_type-> ...
"""
from __future__ import annotations

import os
import re
import tarfile

import pandas as pd

from ..io_utils import download as _dl
from ..schema import COLUMNS

TAR_URL = "https://data.caltech.edu/api/records/aeffy-dcr62/files/public_release_20230228_eighth.tar.gz/content"
SQL = "mps_eighth.sql"
WANT = {"public_release.sample_process", "public_release.sample_parent",
        "public_release.process", "public_release.process_detail",
        "public_release.sample", "public_release.collection__sample"}
NULL = "\\N"


def download(raw_dir, meta):
    tarp = os.path.join(raw_dir, "eighth.tar.gz")
    _dl(TAR_URL, tarp)
    if not os.path.exists(os.path.join(raw_dir, SQL)):
        with tarfile.open(tarp) as t:
            t.extractall(raw_dir)


def parse(raw_dir, meta) -> pd.DataFrame:
    path = os.path.join(raw_dir, SQL)
    sp, sparent, proc, pdetail, samp, colsamp = [], [], [], {}, [], []
    cur = idx = None
    with open(path, errors="replace") as f:
        for line in f:
            if cur is None:
                m = re.match(r"COPY (\S+) \(([^)]*)\) FROM stdin;", line)
                if m and m.group(1) in WANT:
                    cur = m.group(1)
                    cols = [c.strip().strip('"') for c in m.group(2).split(",")]
                    idx = {c: i for i, c in enumerate(cols)}
                continue
            if line.startswith("\\."):
                cur = None
                continue
            row = line.rstrip("\n").split("\t")
            try:
                if cur == "public_release.sample_process":
                    sp.append((row[idx["sample_id"]], row[idx["process_id"]], row[idx["relationship"]]))
                elif cur == "public_release.sample_parent":
                    sparent.append((row[idx["parent_id"]], row[idx["child_id"]]))
                elif cur == "public_release.process":
                    proc.append((row[idx["id"]], row[idx["machine_name"]], row[idx["process_detail_id"]]))
                elif cur == "public_release.process_detail":
                    pdetail[row[idx["id"]]] = (row[idx["type"]], row[idx["technique"]])
                elif cur == "public_release.sample":
                    samp.append((row[idx["id"]], row[idx["type"]]))
                elif cur == "public_release.collection__sample":
                    colsamp.append((row[idx["sample_id"]], row[idx["collection_id"]]))
            except IndexError:
                continue

    rows = []

    def add(h, rel, t, htype, ttype, prov):
        rows.append((h, rel, t, "", rel.replace("_", " "), "", htype, ttype, "mekg", prov))

    for s, p, rel in sp:
        rel = (rel.strip() if rel and rel != NULL else "related") or "related"
        add(f"sample:{s}", f"sample_{rel}_process", f"process:{p}", "Sample", "Process", "mps:sample_process")
    for par, ch in sparent:
        add(f"sample:{ch}", "derived_from", f"sample:{par}", "Sample", "Sample", "mps:sample_parent")
    for pid, machine, did in proc:
        if machine and machine != NULL:
            add(f"process:{pid}", "uses_machine", f"machine:{machine}", "Process", "Machine", "mps:process")
        if did in pdetail:
            ptype, tech = pdetail[did]
            if ptype and ptype != NULL:
                add(f"process:{pid}", "has_process_type", f"ptype:{ptype}", "Process", "ProcessType", "mps:process_detail")
            if tech and tech != NULL:
                add(f"process:{pid}", "has_technique", f"technique:{tech}", "Process", "Technique", "mps:process_detail")
    for sid, stype in samp:
        if stype and stype != NULL:
            add(f"sample:{sid}", "has_sample_type", f"stype:{stype}", "Sample", "SampleType", "mps:sample")
    for sid, cid in colsamp:
        add(f"sample:{sid}", "in_collection", f"collection:{cid}", "Sample", "Collection", "mps:collection__sample")

    return pd.DataFrame(rows, columns=COLUMNS)
