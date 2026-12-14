"""Phase 0.5 — provenance harvest: attach per-edge source-paper year/doi.

Additive & non-destructive in spirit: loads processed/<kg>/triples.parquet, derives
a `year` (and `doi` where available) per edge from the head_id / raw provenance, and
rewrites the parquet WITH the optional columns (schema.OPTIONAL_COLUMNS). Row set and
(head,relation,tail) are unchanged → triple counts / sanity / Go-No-Go untouched.

DOI→year uses Crossref with a persistent local cache (raw/_provenance_cache/), so a
re-run is instant and a long run is resumable.

  python -m data_pipeline.harvest_provenance <kg> [<kg> ...]
  python -m data_pipeline.harvest_provenance --list
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import pandas as pd

PHASE0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed")
RAW = os.path.join(DATA_ROOT, "raw")
CACHE = os.path.join(RAW, "_provenance_cache")
os.makedirs(CACHE, exist_ok=True)

_YEAR = re.compile(r"(?:19|20)\d{2}")


def year_from_text(s) -> str:
    """First plausible 4-digit year in a Year/Date string, else ''."""
    if s is None:
        return ""
    m = _YEAR.search(str(s))
    return m.group(0) if m else ""


def crossref_years(dois, cache_name, mailto=os.environ.get("SCIKGFM_CONTACT_EMAIL", ""), sleep=0.05) -> dict:
    """Resolve {doi: 'YYYY'} via Crossref, persisting a JSON cache; resumable."""
    path = os.path.join(CACHE, cache_name)
    cache = json.load(open(path)) if os.path.exists(path) else {}
    uniq = [d for d in dict.fromkeys(dois) if d]
    todo = [d for d in uniq if d not in cache]
    print(f"  crossref: {len(uniq)} unique DOIs, {len(todo)} to resolve "
          f"({len(uniq) - len(todo)} cached)", flush=True)
    for k, d in enumerate(todo):
        url = ("https://api.crossref.org/works/" + urllib.parse.quote(d, safe="")
               + "?mailto=" + mailto)
        yr = ""
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": f"SciKG-Transfer/0.5 (mailto:{mailto})"})
            with urllib.request.urlopen(req, timeout=15) as r:
                msg = json.load(r)["message"]
            for key in ("published-print", "published-online", "issued", "created"):
                dp = (msg.get(key) or {}).get("date-parts") or []
                if dp and dp[0] and dp[0][0]:
                    yr = str(dp[0][0])
                    break
        except Exception:
            yr = ""
        cache[d] = yr
        if (k + 1) % 50 == 0:
            json.dump(cache, open(path, "w"))
            print(f"  crossref {k + 1}/{len(todo)} done", flush=True)
        time.sleep(sleep)
    json.dump(cache, open(path, "w"))
    return cache


def crossref_titles(titles, cache_name, mailto=os.environ.get("SCIKGFM_CONTACT_EMAIL", ""), sleep=0.05) -> dict:
    """Resolve {normalized_title: 'YYYY'} via Crossref bibliographic search; cached."""
    path = os.path.join(CACHE, cache_name)
    cache = json.load(open(path)) if os.path.exists(path) else {}

    def k(t):
        return " ".join(str(t).strip().lower().split())

    seen = {}
    for t in titles:
        kk = k(t)
        if kk and kk not in cache and kk not in seen:
            seen[kk] = t
    print(f"  crossref-title: {len(seen)} titles to resolve", flush=True)
    for kk, t in seen.items():
        yr = ""
        try:
            url = ("https://api.crossref.org/works?rows=1&query.bibliographic="
                   + urllib.parse.quote(str(t)) + "&mailto=" + mailto)
            req = urllib.request.Request(
                url, headers={"User-Agent": f"SciKG-Transfer/0.5 (mailto:{mailto})"})
            with urllib.request.urlopen(req, timeout=15) as r:
                items = json.load(r)["message"].get("items", [])
            if items:
                m = items[0]
                for key in ("published-print", "published-online", "issued", "created"):
                    dp = (m.get(key) or {}).get("date-parts") or []
                    if dp and dp[0] and dp[0][0]:
                        yr = str(dp[0][0])
                        break
        except Exception:
            yr = ""
        cache[kk] = yr
        time.sleep(sleep)
    json.dump(cache, open(path, "w"))
    return cache


def _rewrite(name: str, df: pd.DataFrame):
    out = os.path.join(PROC, name, "triples.parquet")
    n0 = len(pd.read_parquet(out, columns=["head_id"]))
    assert len(df) == n0, f"row count changed {n0}->{len(df)} (refusing to write)"
    df.to_parquet(out, index=False)
    yr = df["year"].astype(str).str.len().gt(0).sum() if "year" in df else 0
    doi = df["doi"].astype(str).str.len().gt(0).sum() if "doi" in df else 0
    print(f"[{name}] {len(df)} triples | year {yr} ({100*yr/max(1,len(df)):.0f}%) "
          f"| doi {doi} ({100*doi/max(1,len(df)):.0f}%)", flush=True)


# --- per-KG harvesters ------------------------------------------------------

def harvest_mea():
    name = "mea"
    df = pd.read_parquet(os.path.join(PROC, name, "triples.parquet"))
    raw = pd.read_csv(os.path.join(RAW, "mea", "source", "Module I", "database.csv"),
                      encoding="gbk").dropna(how="all").reset_index(drop=True)
    yr = pd.to_numeric(raw.get("Year"), errors="coerce")
    idx2yr = {i: (str(int(y)) if pd.notna(y) else "") for i, y in yr.items()}
    num = df["head_id"].str.extract(r"^mea:(\d+)$")[0]
    df["year"] = num.map(lambda x: idx2yr.get(int(x), "") if pd.notna(x) else "")
    df["doi"] = ""
    _rewrite(name, df)


def _load_csv(path):
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(path, encoding=enc)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(path, encoding="utf-8", encoding_errors="replace")


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "_", str(s).strip().lower()).strip("_")


def _attach_rownum_year(name, csv_path, encoding, year_col, dropna_all=False):
    """Generic: head `name:{i}` -> raw row i -> year from `year_col`; doi=''."""
    df = pd.read_parquet(os.path.join(PROC, name, "triples.parquet"))
    raw = pd.read_csv(csv_path, encoding=encoding)
    if dropna_all:
        raw = raw.dropna(how="all")
    raw = raw.reset_index(drop=True)
    yr = pd.to_numeric(raw.get(year_col), errors="coerce")
    idx2yr = {i: (str(int(y)) if pd.notna(y) else "") for i, y in yr.items()}
    num = df["head_id"].str.extract(rf"^{re.escape(name)}:(\d+)$")[0]
    df["year"] = num.map(lambda x: idx2yr.get(int(x), "") if pd.notna(x) else "")
    df["doi"] = ""
    _rewrite(name, df)


def harvest_pemfc_npmc():
    _attach_rownum_year("pemfc_npmc",
                        os.path.join(RAW, "pemfc_npmc", "source", "database.csv"),
                        "latin-1", "Year")


def harvest_zif_orr():
    # head index = filled-table row i; year lives in the positionally-joined unfilled table
    _attach_rownum_year("zif_orr",
                        os.path.join(RAW, "zif_orr", "source", "Data_Preprocessing",
                                     "database_unfilled.csv"),
                        "latin-1", "Year")


def harvest_dash():
    name = "dash"
    df = pd.read_parquet(os.path.join(PROC, name, "triples.parquet"))
    dbdir = os.path.join(RAW, "dash", "source", "Machine Learning Script and Databases",
                         "Machine Learning Databases and Script",
                         "Domain Knowledge Database Preprocessing")
    tables = {"act": os.path.join(dbdir, "Activity", "OER_activity.csv"),
              "sta": os.path.join(dbdir, "Stability", "OER_stability.csv")}
    h2yr, h2doi = {}, {}
    for tag, path in tables.items():
        if not os.path.exists(path):
            hits = glob.glob(os.path.join(RAW, "dash", "**", os.path.basename(path)),
                             recursive=True)
            if not hits:
                continue
            path = hits[0]
        raw = _load_csv(path).reset_index(drop=True)
        dcol, pdate = raw.get("DOI"), raw.get("Published Date")
        for i in range(len(raw)):
            h = f"dash:{tag}:{i}"
            if dcol is not None and pd.notna(dcol.iloc[i]):
                d = str(dcol.iloc[i]).strip()
                if d and d.lower() != "nan":
                    h2doi[h] = d
            if pdate is not None and pd.notna(pdate.iloc[i]):
                y = year_from_text(pdate.iloc[i])
                if y:
                    h2yr[h] = y
    df["year"] = df["head_id"].map(lambda h: h2yr.get(h, ""))
    df["doi"] = df["head_id"].map(lambda h: h2doi.get(h, ""))
    _rewrite(name, df)


def harvest_co2rr():
    name = "co2rr"
    df = pd.read_parquet(os.path.join(PROC, name, "triples.parquet"))
    hits = glob.glob(os.path.join(RAW, "co2rr", "**", "unfilled database.csv"),
                     recursive=True)
    raw = pd.read_csv(sorted(hits, key=len)[0], encoding="gbk").reset_index(drop=True)
    dcol = raw.get("DOI")
    idx2doi = {}
    if dcol is not None:
        for i, d in dcol.items():
            d = str(d).strip()
            idx2doi[i] = d if d and d.lower() != "nan" else ""
    num = df["head_id"].str.extract(r"^co2rr:(\d+)$")[0]
    df["doi"] = num.map(lambda x: idx2doi.get(int(x), "") if pd.notna(x) else "")
    years = crossref_years([d for d in df["doi"].unique() if d], "co2rr_doi_year.json")
    df["year"] = df["doi"].map(lambda d: years.get(d, ""))
    _rewrite(name, df)


def harvest_matgo():
    name = "matgo"
    df = pd.read_parquet(os.path.join(PROC, name, "triples.parquet"))
    base = os.path.join(RAW, "matgo", "source", "Bibliometric Interconnected Network Graph")
    h2yr, h2doi = {}, {}
    for folder in sorted(glob.glob(os.path.join(base, "*"))):
        if not os.path.isdir(folder):
            continue
        cell = _slug(os.path.basename(folder))
        mains = [p for p in glob.glob(os.path.join(folder, "*.csv"))
                 if os.path.basename(p) not in ("Coexistence.csv", "Occurence_Element_Total.csv")]
        for mp in mains:
            raw = pd.read_csv(mp, dtype=str, keep_default_na=False)
            raw.columns = [c.lstrip("﻿").strip() for c in raw.columns]
            dcol = raw["DOI"] if "DOI" in raw.columns else None
            datecol = raw["Indexed_Date"] if "Indexed_Date" in raw.columns else None
            for i in range(len(raw)):
                h = f"matgo:paper:{cell}:{i}"
                if dcol is not None:
                    d = str(dcol.iloc[i]).strip()
                    if d and d.lower() not in ("none", "nan", ""):
                        h2doi[h] = d
                if datecol is not None:
                    y = year_from_text(datecol.iloc[i])
                    if y:
                        h2yr[h] = y
    df["year"] = df["head_id"].map(lambda h: h2yr.get(h, ""))
    df["doi"] = df["head_id"].map(lambda h: h2doi.get(h, ""))
    _rewrite(name, df)


def harvest_battery():
    """Material-aggregated KG: edge = (mat, has_<prop>, bucket). Attach the
    FIRST-reported year = min(Date.year) over the raw rows mapping to that edge,
    plus the DOI of that earliest row. Replicates battery.py's quartile bucketing."""
    name = "battery"
    df = pd.read_parquet(os.path.join(PROC, name, "triples.parquet"))
    raw = pd.read_csv(os.path.join(RAW, "battery", "ext", "battery.csv"),
                      usecols=lambda c: c in ("Name", "Property", "Value", "DOI", "Date"))
    raw = raw[raw["Name"].notna()].reset_index(drop=True)
    rel_map = {"Capacity": "has_capacity", "Voltage": "has_voltage", "Energy": "has_energy",
               "Coulombic Efficiency": "has_coulombic_efficiency",
               "Conductivity": "has_conductivity"}
    has_doi, has_date = "DOI" in raw.columns, "Date" in raw.columns
    rec = {}
    L = ["very-low", "low", "high", "very-high"]
    for prop, rel in rel_map.items():
        sub = raw[raw["Property"] == prop]
        if sub.empty:
            continue
        ttype = rel.replace("has_", "") + "_class"
        vals = pd.to_numeric(sub["Value"], errors="coerce")
        q1, q2, q3 = vals.quantile([.25, .5, .75]).values
        for j in range(len(sub)):
            v = vals.iloc[j]
            if pd.isna(v):
                continue
            b = L[0] if v < q1 else L[1] if v < q2 else L[2] if v < q3 else L[3]
            key = (f"mat:{str(sub['Name'].iloc[j]).lower()}", rel, f"{ttype}:{b}")
            y = year_from_text(sub["Date"].iloc[j]) if has_date else ""
            d = str(sub["DOI"].iloc[j]).strip() if (has_doi and pd.notna(sub["DOI"].iloc[j])) else ""
            d = d if d.lower() != "nan" else ""
            cur = rec.get(key)
            if cur is None or (y and (not cur[0] or y < cur[0])):
                rec[key] = (y, d)
    keys = list(zip(df["head_id"], df["relation_id"], df["tail_id"]))
    df["year"] = [rec.get(k, ("", ""))[0] for k in keys]
    df["doi"] = [rec.get(k, ("", ""))[1] for k in keys]
    _rewrite(name, df)


def harvest_pem_electrolyzer():
    """CD table (head pem_electrolyzer:{i}) has a Year column; ST table
    (head pem_electrolyzer:st:{i}) has only Title -> resolve via the CD title->year
    map, falling back to Crossref bibliographic search for unmatched titles."""
    name = "pem_electrolyzer"
    df = pd.read_parquet(os.path.join(PROC, name, "triples.parquet"))
    base = os.path.join(RAW, "pem_electrolyzer", "source", "Part I Data Preprocessing")
    cd = pd.read_csv(os.path.join(base, "database_unfilled_CD.csv"),
                     encoding="gb18030").reset_index(drop=True)
    st = pd.read_csv(os.path.join(base, "database_filled_ST.csv"),
                     encoding="gb18030").reset_index(drop=True)

    def norm(t):
        return " ".join(str(t).strip().lower().split())

    cd_yr = pd.to_numeric(cd.get("Year"), errors="coerce")
    cd_idx2yr = {i: (str(int(y)) if pd.notna(y) else "") for i, y in cd_yr.items()}
    title2yr = {}
    if "Title" in cd.columns:
        for t, y in zip(cd["Title"], cd_yr):
            if pd.notna(t) and pd.notna(y):
                title2yr.setdefault(norm(t), str(int(y)))

    st_titles = st["Title"] if "Title" in st.columns else None
    st_idx2yr, need = {}, []
    for i in range(len(st)):
        t = None if st_titles is None else st_titles.iloc[i]
        if t is None or (isinstance(t, float) and pd.isna(t)):
            continue
        y = title2yr.get(norm(t))
        if y:
            st_idx2yr[i] = y
        else:
            need.append((i, str(t)))
    if need:
        cr = crossref_titles([t for _, t in need], "pem_electrolyzer_title_year.json")
        for i, t in need:
            st_idx2yr[i] = cr.get(norm(t), "")

    def yr_for(h):
        m = re.match(r"^pem_electrolyzer:st:(\d+)$", h)
        if m:
            return st_idx2yr.get(int(m.group(1)), "")
        m = re.match(r"^pem_electrolyzer:(\d+)$", h)
        if m:
            return cd_idx2yr.get(int(m.group(1)), "")
        return ""

    df["year"] = df["head_id"].map(yr_for)
    df["doi"] = ""
    _rewrite(name, df)


HARVEST = {
    "battery": harvest_battery,    # material-aggregated -> first-reported year per (mat,prop,bucket)
    "pem_electrolyzer": harvest_pem_electrolyzer,  # CD: Year col; ST: title->year (CD map / Crossref)
    "mea": harvest_mea,            # Year column
    "pemfc_npmc": harvest_pemfc_npmc,  # Year column
    "zif_orr": harvest_zif_orr,    # Year column (unfilled table)
    "dash": harvest_dash,          # DOI + Published Date
    "co2rr": harvest_co2rr,        # DOI column -> Crossref year
    "matgo": harvest_matgo,        # DOI + Indexed_Date per cell
}

if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] == "--list":
        print("harvesters:", ", ".join(sorted(HARVEST)))
        sys.exit(0)
    for nm in args:
        if nm not in HARVEST:
            print(f"no harvester for '{nm}' (have: {', '.join(sorted(HARVEST))})")
            continue
        HARVEST[nm]()
