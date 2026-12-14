"""Phase 0 harvest — ENSDF adopted nuclear level schemes + gamma transitions (id="ensdf").

Source
------
  ENSDF (Evaluated Nuclear Structure Data File), produced by the International
  Network of Nuclear Structure and Decay Data Evaluators (NSDD) coordinated by
  the IAEA, maintained at NNDC/BNL.  Dataset DOI: 10.18139/nndc.ensdf/1845010.

  DOWNLOADED FROM THE IAEA Nuclear Data Section "LiveChart of Nuclides" API
  (not from NNDC), which serves the current ENSDF adopted levels and gammas:
      https://nds.iaea.org/relnsd/v1/data?fields=levels&nuclides=<A><sym>
      https://nds.iaea.org/relnsd/v1/data?fields=gammas&nuclides=<A><sym>
  Nuclide list from:
      https://nds.iaea.org/relnsd/v1/data?fields=ground_states&nuclides=all

License (verified 2026-07-22)
-----------------------------
  NNDC/BNL publishes NO license for ENSDF (checked nndc.bnl.gov/ensdf/,
  /ensdfarchivals/, about.jsp, NDSPolicies.pdf, citations.pdf, and the DataCite
  record for 10.18139/nndc.ensdf/1845010 — rightsList is empty).  BNL is a
  DOE-contractor-operated lab, so US-Gov public domain cannot be presumed.

  The IAEA NDS distribution channel (nds.iaea.org, LiveChart API) is governed by
  the IAEA Terms of Use (footer link of nds.iaea.org and of the LiveChart API
  guide -> nucleus.iaea.org/Pages/Others/Terms-Of-Use.aspx), which read
  verbatim: "To ensure wide dissemination of its information, the IAEA is
  committed to making its content freely available and encourages the use,
  reproduction and dissemination of the text, multimedia and data presented.
  Content may be adapted, translated, copied, printed and downloaded for
  private study, research and teaching purposes, and for use in commercial and
  non-commercial products or services, provided that appropriate
  acknowledgement of the IAEA as the source is given and that the IAEA's
  endorsement of users' views, products or services is not stated or implied
  in any way."  -> explicit attribution-conditioned redistribution permission
  (CC-BY-equivalent in substance).  Recorded as "IAEA-ToU-attribution".

  Citation (per NNDC guideline for >10 nuclides): "From ENSDF database as of
  July 22, 2026. Version available at http://www.nndc.bnl.gov/ensarchivals/"

Schema (5 relation types)
-------------------------
  (nuclide:<A><sym>      has_element           elem:<sym>)         # periodic-table bridge
  (nuclide:<A><sym>      has_level             level:<A><sym>_<idx>)
  (level:<A><sym>_<i>    gamma_transitions_to  level:<A><sym>_<j>) # adopted gammas
  (level:<A><sym>_<idx>  has_energy_bin        bin:level_energy_...)
  (level:<A><sym>_<idx>  has_spin_parity       class:jp_...)       # same ids as nubase KG

  nuclide:<A><sym> ids are IDENTICAL to the nubase KG's nuclide ids and
  class:jp_* ids reuse the same normalisation, so ensdf (level schemes) bridges
  nubase (ground-state masses/decay) through nuclides, elements and Jpi classes.
  ENSDF is orthogonal-but-related to nubase: nubase = ground-state properties,
  ensdf = full excited-level schemes + gamma-decay structure.

Binning
-------
  Level excitation energies: QUARTILE bins (very_low / low / high / very_high)
  over all adopted-level energies with a known absolute energy (levels whose
  energy carries an unknown reference shift, e.g. "X+...", are excluded from
  binning but keep their has_level / has_spin_parity / gamma edges).
  Bin ids record the rounded keV edges: bin:level_energy_<lo>_<hi>_kev.

Coverage (2026-07-22 build)
---------------------------
  Adopted LEVELS: ALL 3,388 ENSDF nuclides (complete).
  Adopted GAMMAS: the 960 nuclides cached under data/raw/ensdf/gammas/ at
  build time (download halted at coordinator request; the cached set is the
  lexicographic prefix of the nuclide-slug ordering used by download()).
  Rerunning `--download` resumes the remaining gamma files deterministically;
  rebuilding then extends gamma_transitions_to coverage to all nuclides.
  No data were fabricated; partial gamma coverage is a documented subset.

Year / DOI columns
------------------
  year = year of the per-nuclide ENSDF evaluation publication cut-off date
  (genuine, from the API's ENSDF_publication_cut-off field); rows for nuclides
  without a cut-off date get the ENSDF consultation year.  doi = the ENSDF
  dataset DOI 10.18139/nndc.ensdf/1845010 on every row.

Run
---
  python data_pipeline/harvest_ensdf.py            # build (downloads if raw missing)
  python data_pipeline/harvest_ensdf.py --download # force (re-)download only
"""
from __future__ import annotations

import csv
import io
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
_HERE  = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW    = os.path.join(DATA_ROOT, "raw",       "ensdf")
PROC   = os.path.join(DATA_ROOT, "processed", "ensdf")

API           = "https://nds.iaea.org/relnsd/v1/data"
UA            = "Mozilla/5.0 (SciKGFM harvest)"
SOURCE_DOMAIN = "ensdf"
KG_DOI        = "10.18139/nndc.ensdf/1845010"
FALLBACK_YEAR = 2026          # year the database was consulted
MAX_TRIPLES   = 2_000_000     # corpus cap (not reached; asserted at the end)

GS_FILE = os.path.join(RAW, "ground_states_all.csv")


# ---------------------------------------------------------------------------
# Jpi normalisation — IDENTICAL to harvest_nubase.py so class:jp_* ids bridge.
# ---------------------------------------------------------------------------

def _clean_jpi(raw: str) -> str | None:
    s = raw.strip()
    if not s:
        return None
    s = re.sub(r"\s+T=\S+", "", s).strip()
    s = s.rstrip("*#").strip()
    s = s.replace("(", "").replace(")", "")
    s = s.split(",")[0].strip()
    return s or None


def _jpi_id(jpi: str) -> str | None:
    s = jpi
    if s.endswith("+"):
        s = s[:-1] + "p"
    elif s.endswith("-"):
        s = s[:-1] + "m"
    s = s.replace("/", "_")
    s = re.sub(r"[^A-Za-z0-9_]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_").lower()
    return s or None


def _slug(v: float) -> str:
    iv = int(round(v))
    return f"neg{abs(iv)}" if iv < 0 else str(iv)


def _sym_title(sym: str) -> str:
    if sym == "n":
        return "n"
    return sym[0].upper() + sym[1:].lower()


def _cutoff_year(s: str) -> int | None:
    """'22-Jan-2008' -> 2008."""
    m = re.search(r"(\d{4})\s*$", str(s).strip())
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------

def _get(url: str, tries: int = 4) -> str:
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as ex:            # noqa: BLE001 — retry then re-raise
            last = ex
            time.sleep(2.0 * (k + 1))
    raise RuntimeError(f"download failed after {tries} tries: {url}") from last


def _nuc_slug(z: int, n: int, sym: str) -> str:
    return f"{z + n}{sym.lower()}"


def _fetch_one(field: str, nuc: str) -> tuple[str, str, bool]:
    """Fetch one (field, nuclide) CSV; returns (nuc, text, is_valid)."""
    txt = _get(f"{API}?fields={field}&nuclides={nuc}")
    ok = txt.startswith("z,n,symbol")       # API returns bare '0' / HTML on no-data
    return nuc, txt, ok


def download() -> None:
    os.makedirs(RAW, exist_ok=True)
    if not os.path.exists(GS_FILE):
        print("[download] nuclide list (ground_states, nuclides=all) ...")
        txt = _get(f"{API}?fields=ground_states&nuclides=all")
        assert txt.startswith("z,n,symbol"), "unexpected ground_states payload"
        with open(GS_FILE, "w") as fh:
            fh.write(txt)

    gs = pd.read_csv(GS_FILE, dtype=str, keep_default_na=False)
    nucs = sorted({_nuc_slug(int(r["z"]), int(r["n"]), r["symbol"])
                   for _, r in gs.iterrows()})
    print(f"[download] {len(nucs)} nuclides")

    for field in ("levels", "gammas"):
        outdir = os.path.join(RAW, field)
        os.makedirs(outdir, exist_ok=True)
        todo = [n for n in nucs
                if not os.path.exists(os.path.join(outdir, f"{n}.csv"))]
        print(f"[download] {field}: {len(todo)} to fetch "
              f"({len(nucs) - len(todo)} cached)")
        done = 0
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = {ex.submit(_fetch_one, field, n): n for n in todo}
            for fut in as_completed(futs):
                nuc, txt, ok = fut.result()
                # cache everything; empty file marks "no data for this nuclide"
                with open(os.path.join(outdir, f"{nuc}.csv"), "w") as fh:
                    fh.write(txt if ok else "")
                done += 1
                if done % 250 == 0:
                    print(f"  [{field}] {done}/{len(todo)}")
    print("[download] complete")


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def _read_raw(field: str) -> pd.DataFrame:
    parts = []
    d = os.path.join(RAW, field)
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        if not f.endswith(".csv") or os.path.getsize(p) == 0:
            continue
        parts.append(pd.read_csv(p, dtype=str, keep_default_na=False))
    df = pd.concat(parts, ignore_index=True)
    # 'ENSDF_publication_cut-off' -> 'ensdf_publication_cut_off' (itertuples-safe)
    df.columns = [c.strip().lower().replace("-", "_") for c in df.columns]
    print(f"[raw] {field}: {len(df):,} rows from {len(parts)} nuclides")
    return df


def build() -> None:
    os.makedirs(PROC, exist_ok=True)
    lev = _read_raw("levels")
    gam = _read_raw("gammas")

    for df in (lev, gam):
        df["A"] = df["z"].astype(int) + df["n"].astype(int)
        df["sym_lo"] = df["symbol"].map(str.strip).map(str.lower)

    # ── quartile bins over absolute level energies ──────────────────────────
    def _abs_energy(row) -> float | None:
        if str(row.get("energy_shift", "")).strip():
            return None                       # energy relative to unknown ref
        try:
            return float(row["energy"])
        except (ValueError, TypeError):
            return None

    lev["e_kev"] = lev.apply(_abs_energy, axis=1)
    evals = lev["e_kev"].dropna().astype(float)
    q25, q50, q75 = (float(np.percentile(evals, q)) for q in (25, 50, 75))
    emin, emax = float(evals.min()), float(evals.max())
    print(f"[bins] level energy quartiles = [{q25:.1f}, {q50:.1f}, {q75:.1f}] keV "
          f"(n={len(evals):,}, min={emin:.1f}, max={emax:.1f})")

    def _bin_entity(lo: float, hi: float, label: str):
        bid = f"bin:level_energy_{_slug(lo)}_{_slug(hi)}_kev"
        txt = f"{label} level energy (keV: {int(round(lo))} to {int(round(hi))})"
        return bid, txt

    BINS = {
        "very_low":  _bin_entity(emin, q25, "very low"),
        "low":       _bin_entity(q25,  q50, "low"),
        "high":      _bin_entity(q50,  q75, "high"),
        "very_high": _bin_entity(q75, emax, "very high"),
    }

    def _assign(e: float):
        if e < q25:
            return BINS["very_low"]
        if e < q50:
            return BINS["low"]
        if e < q75:
            return BINS["high"]
        return BINS["very_high"]

    # ── triple emission ─────────────────────────────────────────────────────
    ent:  dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}
    rows: list[tuple] = []

    def _emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov, year):
        ent.setdefault(h_id, (h_txt, h_ty))
        ent.setdefault(t_id, (t_txt, t_ty))
        rels.setdefault(rid, rtxt)
        rows.append((h_id, rid, t_id, h_txt, rtxt, t_txt,
                     h_ty, t_ty, SOURCE_DOMAIN, prov, year, KG_DOI))

    def _nuc_txt(sym_lo: str, A: int) -> str:
        return f"n-{A}" if sym_lo == "n" else f"{_sym_title(sym_lo)}-{A}"

    def _lev_txt(nuc_txt: str, idx: str, e: float | None) -> str:
        if e is None:
            return f"{nuc_txt} level {idx}"
        return f"{nuc_txt} level {idx} ({e:g} keV)"

    seen_nuclide: set[str] = set()
    known_levels: set[str] = set()

    for r in lev.itertuples(index=False):
        A, sym_lo, idx = r.A, r.sym_lo, str(r.idx).strip()
        if not idx.isdigit():
            continue
        nuc_slug = f"{A}{sym_lo}"
        nuc_id   = f"nuclide:{nuc_slug}"
        nuc_txt  = _nuc_txt(sym_lo, A)
        lev_id   = f"level:{nuc_slug}_{idx}"
        e_kev    = float(r.e_kev) if pd.notna(r.e_kev) else None
        lev_txt  = _lev_txt(nuc_txt, idx, e_kev)
        prov     = f"ensdf#{nuc_slug}"
        year     = _cutoff_year(getattr(r, "ensdf_publication_cut_off", "")) \
            or FALLBACK_YEAR
        known_levels.add(lev_id)

        # 1. has_element (once per nuclide) — periodic-table bridge
        if nuc_id not in seen_nuclide:
            seen_nuclide.add(nuc_id)
            elem_id  = f"elem:{sym_lo}"
            elem_txt = _sym_title(sym_lo)
            _emit(nuc_id, nuc_txt, "Nuclide", "has_element", "has element",
                  elem_id, elem_txt, "Element", prov, year)

        # 2. has_level
        _emit(nuc_id, nuc_txt, "Nuclide", "has_level", "has level",
              lev_id, lev_txt, "Level", prov, year)

        # 3. has_energy_bin (absolute energies only)
        if e_kev is not None:
            bid, btxt = _assign(e_kev)
            _emit(lev_id, lev_txt, "Level", "has_energy_bin", "has energy bin",
                  bid, btxt, "Bin", prov, year)

        # 4. has_spin_parity (same class:jp_* ids as the nubase KG)
        jpi = _clean_jpi(str(getattr(r, "jp", "")))
        if jpi:
            sfx = _jpi_id(jpi)
            if sfx:
                _emit(lev_id, lev_txt, "Level",
                      "has_spin_parity", "has spin parity",
                      f"class:jp_{sfx}", f"Jπ = {jpi}", "Class", prov, year)

    # 5. gamma_transitions_to — only between levels present in the level table
    n_gam_skip = 0
    for r in gam.itertuples(index=False):
        A, sym_lo = r.A, r.sym_lo
        si, ei = str(r.start_level_idx).strip(), str(r.end_level_idx).strip()
        if not (si.isdigit() and ei.isdigit()) or si == ei:
            n_gam_skip += 1
            continue
        nuc_slug = f"{A}{sym_lo}"
        h_id, t_id = f"level:{nuc_slug}_{si}", f"level:{nuc_slug}_{ei}"
        if h_id not in known_levels or t_id not in known_levels:
            n_gam_skip += 1
            continue
        nuc_txt = _nuc_txt(sym_lo, A)
        h_txt = ent[h_id][0]
        t_txt = ent[t_id][0]
        prov  = f"ensdf#{nuc_slug}"
        year  = _cutoff_year(getattr(r, "ensdf_publication_cut_off", "")) \
            or FALLBACK_YEAR
        _emit(h_id, h_txt, "Level", "gamma_transitions_to",
              "gamma transitions to", t_id, t_txt, "Level", prov, year)
    print(f"[gammas] skipped {n_gam_skip:,} rows (self/unplaced/unknown level)")

    # ── write outputs ───────────────────────────────────────────────────────
    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id",
        "head_text", "relation_text", "tail_text",
        "head_type", "tail_type",
        "source_domain", "provenance", "year", "doi",
    ])
    df = df.drop_duplicates()                                   # identical rows
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"])
    df["year"] = df["year"].astype("Int64")
    assert len(df) <= MAX_TRIPLES, f"{len(df)} triples exceeds the 2M cap"
    for col in df.columns:
        if col != "year":
            assert df[col].notna().all(), f"null in {col}"

    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    print(f"\n[output] triples.parquet   ({len(df):,} rows)")

    ent_df = (pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                           columns=["id", "text", "type"]).sort_values("id"))
    ent_df.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    print(f"[output] entities.tsv      ({len(ent_df):,} rows)")

    rel_df = pd.DataFrame(sorted(rels.items()),
                          columns=["relation_id", "relation_text"])
    rel_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)
    print(f"[output] relations.tsv     ({len(rel_df)} rows)")

    print("\n=== SUMMARY ===")
    print(f"triples  : {len(df):,}")
    print(f"entities : {len(ent_df):,}")
    print(f"relations: {len(rel_df)}")
    print("\nRelation counts:")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()      # resumable: skips files already cached under data/raw/ensdf/
    else:
        if not os.path.exists(os.path.join(RAW, "levels")):
            sys.exit("no raw data — run with --download first")
        build()         # builds from whatever is cached (see Coverage note above)
