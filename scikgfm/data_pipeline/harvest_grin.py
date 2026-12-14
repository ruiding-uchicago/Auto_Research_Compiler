"""Phase 0 harvest — USDA National Plant Germplasm System / GRIN-Global (id="grin").

Source
------
USDA-ARS National Plant Germplasm System (NPGS), managed in GRIN-Global
(https://npgsweb.ars-grin.gov/gringlobal/). The complete NPGS accession
collection is published to GBIF as the occurrence dataset

  "United States National Plant Germplasm System Collection"
  GBIF datasetKey : 85802736-f762-11e1-a439-00145eb45e9a
  GBIF portal     : https://www.gbif.org/dataset/85802736-f762-11e1-a439-00145eb45e9a
  Publisher       : USDA, Agricultural Research Service, National Plant Germplasm System
  Bulk DwC-A      : https://orphans.gbif.org/US/85802736-f762-11e1-a439-00145eb45e9a.zip
                    (5.7 MB zip -> occurrence.txt, 313,949 accession records)
  Snapshot date   : 2018-03-09 (DwC-A build), rescued/hosted by GBIF
  Retrieved       : 2026-07-22

Why GBIF and not the GRIN-Global site directly
-----------------------------------------------
The GRIN-Global public site (npgsweb.ars-grin.gov) is an ASP.NET WebForms app
with no scriptable bulk/JSON endpoint (per-accession detail pages carry the
passport data but there is no bulk export short of driving the WebForms search
grid 313k times). data.gov's CKAN API and Ag Data Commons are behind bot
protection; Genesys' API is OAuth-walled. GBIF re-publishes the *same* USDA NPGS
passport records as a single Darwin Core Archive that IS bulk-downloadable and
scriptable, so we use it as the access mechanism. The records are USDA-authored
US-Government works (public domain, 17 U.S.C. sec. 105); GBIF's mediation copy is
additionally declared CC-BY-4.0. Both permit redistribution.

License (VERIFIED)
------------------
US-Government Public Domain (data authored by USDA-ARS, a US federal agency;
17 U.S.C. sec. 105). GBIF dataset metadata additionally declares the mediated
copy under Creative Commons Attribution 4.0 International:
  dataset.license = "http://creativecommons.org/licenses/by/4.0/legalcode"
  (read from https://api.gbif.org/v1/dataset/85802736-f762-11e1-a439-00145eb45e9a)
We ship it as US-Gov-PD (with attribution to USDA-ARS NPGS / GRIN-Global) and
record the CC-BY-4.0 mediation for lineage. redistribute = True either way.

What the triples encode  (categorical passport facts, one node per accession)
-----------------------------------------------------------------------------
For each accession (GRIN internal id = DwC catalogNumber):

  accession:<id> --has_taxon-->               taxon:<name-slug>       (scientificName)
  accession:<id> --held_at-->                 class:genebank/<code>   (institutionCode, an NPGS site)
  accession:<id> --originated_in_country-->   class:country/<iso3>    (country, when present)

The target schema also lists (accession, has_improvement_status, status). The
biological/improvement status (FAO/Bioversity SAMPSTAT) is NOT present in this
DwC-A: the establishmentMeans and dynamicProperties columns are empty for every
record. We therefore DO NOT emit that relation rather than fabricate a status.
Three core relations remain (>= 2 required).

No continuous values -> no binning, no measurement-event reification: every fact
is a plain categorical triple. No trajectory data.

Cap
---
the harvest conventions caps a single KG at ~2M triples. This KG yields ~0.9M triples
(311k accessions x up to 3 relations), which is under the cap, so NO subsampling
is applied. The cap check is logged at the end.

Outputs (additive; only under data/{raw,processed}/grin/):
  data/processed/grin/triples.parquet
  data/processed/grin/entities.tsv
  data/processed/grin/relations.tsv

Run:
    python -m data_pipeline.harvest_grin
"""
from __future__ import annotations

import os
import re
import urllib.request
import zipfile

import pandas as pd

try:
    import pycountry
except Exception:  # pragma: no cover
    pycountry = None

# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "grin")
PROC = os.path.join(DATA_ROOT, "processed", "grin")

DATASET_KEY = "85802736-f762-11e1-a439-00145eb45e9a"
_ZIP_URL = f"https://orphans.gbif.org/US/{DATASET_KEY}.zip"
_ZIP = os.path.join(RAW, "npgs_dwca.zip")

SOURCE_DOMAIN = "grin"
CAP = 2_000_000

RELATIONS = {
    "has_taxon": "has taxon",
    "held_at": "held at",
    "originated_in_country": "originated in country",
}

# ---------------------------------------------------------------------------
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-]+")


def _slug(s: str) -> str:
    s = _WS.sub("_", str(s).strip().lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _country_name(iso3: str) -> str:
    """ISO3 -> readable name; fall back to the raw code for historical/aggregate
    codes (e.g. SUN=USSR) that pycountry does not resolve."""
    if pycountry is not None:
        c = pycountry.countries.get(alpha_3=iso3.upper())
        if c is not None:
            return c.name
    return iso3.upper()


# ---------------------------------------------------------------------------
def _ensure_zip() -> str:
    if os.path.exists(_ZIP):
        return _ZIP
    os.makedirs(RAW, exist_ok=True)
    print(f"[grin] downloading {_ZIP_URL}")
    tmp = _ZIP + ".part"
    req = urllib.request.Request(_ZIP_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as r, open(tmp, "wb") as f:
        f.write(r.read())
    os.replace(tmp, _ZIP)
    return _ZIP


# ---------------------------------------------------------------------------
def harvest_grin() -> None:
    zip_path = _ensure_zip()
    print(f"[grin] reading occurrence.txt from {zip_path}")

    triples: list[dict] = []
    taxon_seen: dict[str, str] = {}      # id -> text
    gb_seen: set = set()
    ctry_seen: dict[str, str] = {}

    n_rows = 0
    n_acc = set()
    n_no_taxon = 0
    n_no_ctry = 0

    def add(hid, rel, tid, htext, ttext, htype, ttype, prov):
        triples.append(dict(
            head_id=hid, relation_id=rel, tail_id=tid,
            head_text=htext, relation_text=RELATIONS[rel], tail_text=ttext,
            head_type=htype, tail_type=ttype,
            source_domain=SOURCE_DOMAIN, provenance=prov,
        ))

    with zipfile.ZipFile(zip_path) as z, z.open("occurrence.txt") as fh:
        header = fh.readline().decode("utf-8", "replace").rstrip("\n").split("\t")
        idx = {name: i for i, name in enumerate(header)}
        c_cat = idx["catalogNumber"]
        c_sci = idx["scientificName"]
        c_inst = idx["institutionCode"]
        c_ctry = idx["country"]

        def cell(r, i):
            return r[i].strip() if i < len(r) else ""

        for raw in fh:
            line = raw.decode("utf-8", "replace").rstrip("\n")
            r = line.split("\t")
            n_rows += 1

            acc = cell(r, c_cat)
            if not acc:
                continue
            acc_id = f"accession:{_slug(acc)}"
            acc_text = f"NPGS accession {acc}"
            n_acc.add(acc)
            prov = f"grin#{acc}"

            # has_taxon
            sci = cell(r, c_sci)
            if sci:
                tid = f"taxon:{_slug(sci)}"
                taxon_seen.setdefault(tid, sci)
                add(acc_id, "has_taxon", tid, acc_text, sci,
                    "Accession", "Taxon", prov)
            else:
                n_no_taxon += 1

            # held_at (NPGS genebank site code)
            inst = cell(r, c_inst)
            if inst:
                gid = f"class:genebank/{_slug(inst)}"
                gb_seen.add((gid, inst))
                add(acc_id, "held_at", gid, acc_text, inst,
                    "Accession", "Genebank", prov)

            # originated_in_country
            iso3 = cell(r, c_ctry)
            if iso3:
                cid = f"class:country/{_slug(iso3)}"
                cname = _country_name(iso3)
                ctry_seen.setdefault(cid, cname)
                add(acc_id, "originated_in_country", cid, acc_text, cname,
                    "Accession", "Country", prov)
            else:
                n_no_ctry += 1

    print(f"[grin] scanned {n_rows:,} rows · {len(n_acc):,} distinct accessions")
    print(f"[grin] rows without taxon: {n_no_taxon:,} · without country: {n_no_ctry:,}")

    out = pd.DataFrame(triples, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance"])

    before = len(out)
    out = out.drop_duplicates().reset_index(drop=True)
    if before != len(out):
        print(f"[grin] dropped {before - len(out):,} fully-identical duplicate rows")

    assert len(out) > 0, "no triples produced"

    # ---- CAP -------------------------------------------------------------
    if len(out) > CAP:
        print(f"[grin] CAP: {len(out):,} > {CAP:,} — deterministic subsample")
        out = out.sample(n=CAP, random_state=0).reset_index(drop=True)
    else:
        print(f"[grin] CAP OK: {len(out):,} <= {CAP:,} — no subsampling applied")

    # ---- entities.tsv ----------------------------------------------------
    heads = out[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = out[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = pd.concat([heads, tails]).drop_duplicates("id").reset_index(drop=True)

    used = set(out["relation_id"])
    rels = pd.DataFrame([(k, v) for k, v in RELATIONS.items() if k in used],
                        columns=["relation_id", "relation_text"])

    os.makedirs(PROC, exist_ok=True)
    out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # ---- report ----------------------------------------------------------
    print(f"[grin] triples={len(out):,} entities={len(ents):,} relations={len(rels)}")
    print("  by relation:")
    for rel, n in out["relation_id"].value_counts().items():
        print(f"    {rel:24s} {n:,}")
    print("  entity types:")
    for ty, n in ents["type"].value_counts().items():
        print(f"    {ty:12s} {n:,}")


if __name__ == "__main__":
    harvest_grin()
