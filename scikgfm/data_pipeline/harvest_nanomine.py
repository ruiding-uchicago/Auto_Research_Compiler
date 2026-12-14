"""Phase 0.5 provenance harvest — nanomine.

Reads every XML record in data/raw/nanomine/xml/, extracts the internal <ID>
(which matches the head_id suffix after "nm:"), and pulls
  DATA_SOURCE -> Citation -> CommonFields -> PublicationYear   (year)
  DATA_SOURCE -> Citation -> CommonFields -> DOI               (doi)

Mapping:
  nm:<sid>       -> year / doi from the XML whose <ID> == sid
  filler:/polymer: heads -> year="" doi="" (material nodes, no per-paper provenance)

Adds year + doi as ADDITIVE columns; never changes triple counts.

Usage (from project root):
  python -m data_pipeline.harvest_nanomine
"""
from __future__ import annotations

import glob
import os
import re

import pandas as pd
from lxml import etree

from data_pipeline.harvest_provenance import PROC, RAW, _rewrite

_WS = re.compile(r"\s+")


def _first_text(node, *paths) -> str:
    """Return stripped text of first matching element, or ''."""
    for p in paths:
        el = node.find(p)
        if el is not None and el.text:
            return _WS.sub(" ", el.text.strip())
    return ""


def _build_sid_map(xml_dir: str) -> dict:
    """Parse all XMLs; return {sid: (year, doi)}  keyed by internal <ID> text."""
    sid_map: dict[str, tuple[str, str]] = {}
    for path in sorted(glob.glob(os.path.join(xml_dir, "*.xml"))):
        try:
            root = etree.parse(path).getroot()
        except Exception:
            continue
        if root.tag != "PolymerNanocomposite":
            continue
        sid = _first_text(root, "ID")
        if not sid:
            sid = os.path.splitext(os.path.basename(path))[0]
        year = _first_text(root, ".//DATA_SOURCE//PublicationYear")
        doi  = _first_text(root, ".//DATA_SOURCE//DOI")
        # keep only plausible 4-digit years
        if year and not re.fullmatch(r"(?:19|20)\d{2}", year.strip()):
            year = ""
        # normalise DOI: strip leading/trailing whitespace
        doi = doi.strip() if doi else ""
        if doi.lower() in ("", "nan", "none", "n/a"):
            doi = ""
        sid_map[sid] = (year, doi)
    return sid_map


def harvest_nanomine() -> None:
    name = "nanomine"
    xml_dir = os.path.join(RAW, name, "xml")
    parquet_path = os.path.join(PROC, name, "triples.parquet")

    print(f"[{name}] loading triples …", flush=True)
    df = pd.read_parquet(parquet_path)
    n0 = len(df)

    print(f"[{name}] parsing XML corpus in {xml_dir} …", flush=True)
    sid_map = _build_sid_map(xml_dir)
    print(f"[{name}] {len(sid_map)} XML records parsed", flush=True)

    def _lookup(head_id: str) -> tuple[str, str]:
        if head_id.startswith("nm:"):
            sid = head_id[3:]
            return sid_map.get(sid, ("", ""))
        # filler: / polymer: nodes — no per-paper provenance
        return ("", "")

    years, dois = zip(*df["head_id"].map(_lookup)) if n0 > 0 else ([], [])
    df["year"] = pd.array(list(years), dtype="string")
    df["doi"]  = pd.array(list(dois),  dtype="string")

    assert len(df) == n0, f"row count changed {n0}->{len(df)}"

    # --- report stats ---
    yr_n  = df["year"].str.len().gt(0).sum()
    doi_n = df["doi"].str.len().gt(0).sum()
    yrs_valid = df["year"][df["year"].str.len().gt(0)].unique()
    yr_min = min(yrs_valid, default="?")
    yr_max = max(yrs_valid, default="?")

    _rewrite(name, df)

    print(f"[{name}] year: {yr_n}/{n0} ({100*yr_n/max(1,n0):.1f}%)"
          f"  doi: {doi_n}/{n0} ({100*doi_n/max(1,n0):.1f}%)"
          f"  span: {yr_min}–{yr_max}", flush=True)


if __name__ == "__main__":
    harvest_nanomine()
