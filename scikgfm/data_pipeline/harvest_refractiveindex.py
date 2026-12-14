"""Phase 0 harvest — refractiveindex.info optical-constants KG (id="refractiveindex").

Source
------
The refractiveindex.info database (M. N. Polyanskiy), a curated collection of
measured/fitted optical constants n (refractive index) and k (extinction
coefficient) for inorganic, organic, glass and metal materials.

    download: https://refractiveindex.info/download/database/rii-database-2026-05-24.zip
    (13.4 MB; expands to database/catalog-nk.yml + database/data/**.yml)

License (READ from the header of every database YAML, not assumed):
    "# this file is part of refractiveindex.info database
     # refractiveindex.info database is in the public domain
     # copyright and related rights waived via CC0 1.0"
CC0 1.0 — public domain dedication, redistribution of derived data permitted.

Scope
-----
We harvest `catalog-nk.yml` (3,576 pages), which is the n/k optical-constants
catalogue.  The separate `catalog-n2.yml` is NOT harvested: it holds the
*nonlinear* index n2 and assorted mechanical specs (Knoop/Vickers/Mohs hardness,
dn/dT), which are a different physical quantity than the n,k this KG is about.
Dispersion-formula types 7, 8 and 9 (Herzberger / Retro / Exotic) are also
skipped — 5 files in total — rather than risk mis-implementing rare forms.

Each page's DATA block is one of:
    tabulated nk / tabulated n / tabulated k   -> (wavelength, n[, k]) rows
    formula 1..6                               -> coefficients + wavelength_range
Formulas 1-6 are implemented exactly as documented by refractiveindex.info
(wavelength in micrometres) in _eval_formula below and evaluated on a
100-point log grid across each page's stated validity range.

KG model — MEASUREMENT EVENTS ARE REIFIED  (this is the crux for this KG)
-------------------------------------------------------------------------
n and k are functions of wavelength.  Encoding that as `has_n_at_500nm`,
`has_n_at_600nm`, ... would mint a new relation per wavelength and destroy the
shared relation vocabulary across the corpus.  Instead the wavelength is a
property OF THE MEASUREMENT EVENT:

    mat:ag              --has_measurement-->    meas:rii_ag_johnson_n_450_550nm
    meas:rii_ag_..._n   --measures_property-->  class:refractive_index
    meas:rii_ag_..._n   --at_wavelength_bin-->  bin:wavelength_400_500_nm
    meas:rii_ag_..._n   --has_value_bin-->      bin:refractive_index_0p1_0p2
    meas:rii_ag_..._n   --from_dataset-->       class:johnson

Aggregation: for each (page, property, wavelength bin) the MEDIAN value over the
sampled wavelengths inside that bin becomes one measurement event.  A page that
tabulates 500 wavelength points therefore yields at most ~11 events per property,
not 500 near-duplicate triples — the spectral shape survives as the sequence of
per-band values, without dumping the raw curve (cf. the harvest conventions 6).

Materials are keyed by the catalogue's BOOK id (`mat:ag`, `mat:sio2`); the SHELF
and the catalogue DIVIDER (material family, e.g. "Al - Aluminates") are attached
as plain unconditional triples.

Binning: physically meaningful, not quantiles.
    wavelength  VUV / UV-C+B / UV-A / visible thirds / NIR / SWIR / MIR / LWIR / FIR
    n           dielectric and semiconductor brackets (1.0 / 1.3 / 1.5 / 1.7 / 2.0 / 2.5 / 3.0 / 4.0)
    k           decades (transparent <1e-6 ... metallic >10)

year: not carried as a field -> "" (never fabricated).
doi : extracted from the REFERENCES HTML of each page when it contains a
      doi.org link; otherwise "".

Run:
    python -m data_pipeline.harvest_refractiveindex
"""
from __future__ import annotations

import math
import os
import re

import numpy as np
import pandas as pd
import yaml

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "refractiveindex")
PROC = os.path.join(DATA_ROOT, "processed", "refractiveindex")

_DB = os.path.join(RAW, "database")
_CATALOG = os.path.join(_DB, "catalog-nk.yml")
_ZIP_URL = "https://refractiveindex.info/download/database/rii-database-2026-05-24.zip"

SOURCE_DOMAIN = "refractiveindex"
N_GRID = 100          # sample points per formula page

# ---- bin edges -------------------------------------------------------------
# wavelength in nm (source stores micrometres; converted before binning)
_WL_EDGES = [0, 200, 300, 400, 500, 600, 700, 1000, 2000, 5000, 20000, math.inf]
_N_EDGES = [0, 1.0, 1.3, 1.5, 1.7, 2.0, 2.5, 3.0, 4.0, math.inf]
_K_EDGES = [0, 1e-6, 1e-4, 1e-2, 0.1, 1.0, 10.0, math.inf]


def _num_slug(x: float) -> str:
    if x == math.inf:
        return "inf"
    if float(x).is_integer():
        return str(int(x))
    s = f"{x:g}"
    return s.replace(".", "p").replace("-", "neg").replace("+", "")


def _num_txt(x: float) -> str:
    if x == math.inf:
        return "inf"
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


def _bin(prop: str, v: float, edges: list[float], unit: str = "", unit_txt: str = ""):
    if v is None or not math.isfinite(v):
        return None
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= v < hi:
            bid = f"bin:{prop}_{_num_slug(lo)}_{_num_slug(hi)}"
            if unit:
                bid += f"_{unit}"
            txt = f"{_num_txt(lo)}-{_num_txt(hi)}"
            if unit_txt:
                txt += f" {unit_txt}"
            return bid, txt
    return None


_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slug(t: str, maxlen: int = 60) -> str:
    return _SLUG_RE.sub("_", str(t).strip().lower()).strip("_")[:maxlen]


_TAG_RE = re.compile(r"<[^>]+>")
_DOI_RE = re.compile(r"doi\.org/(10\.[^\"'<>\s]+)", re.I)


def _doi_from_refs(refs) -> str:
    if not isinstance(refs, str):
        return ""
    m = _DOI_RE.search(refs)
    return m.group(1).rstrip(".,;") if m else ""


# ---------------------------------------------------------------------------
# Dispersion formulas (refractiveindex.info definitions; wavelength in microns)
# ---------------------------------------------------------------------------
def _eval_formula(kind: int, c: list[float], lam: np.ndarray) -> np.ndarray | None:
    """Return n(lam) for formula types 1-6, or None if unsupported."""
    l2 = lam ** 2
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        if kind == 1:                                   # Sellmeier
            s = np.full_like(lam, c[0] if c else 0.0)
            for i in range(1, len(c) - 1, 2):
                s = s + c[i] * l2 / (l2 - c[i + 1] ** 2)
            return np.sqrt(1.0 + s)
        if kind == 2:                                   # Sellmeier-2
            s = np.full_like(lam, c[0] if c else 0.0)
            for i in range(1, len(c) - 1, 2):
                s = s + c[i] * l2 / (l2 - c[i + 1])
            return np.sqrt(1.0 + s)
        if kind == 3:                                   # Polynomial
            s = np.full_like(lam, c[0] if c else 0.0)
            for i in range(1, len(c) - 1, 2):
                s = s + c[i] * lam ** c[i + 1]
            return np.sqrt(s)
        if kind == 4:                                   # RefractiveIndex.INFO
            s = np.full_like(lam, c[0] if c else 0.0)
            if len(c) > 4:
                s = s + c[1] * lam ** c[2] / (l2 - c[3] ** c[4])
            if len(c) > 8:
                s = s + c[5] * lam ** c[6] / (l2 - c[7] ** c[8])
            for i in range(9, len(c) - 1, 2):
                s = s + c[i] * lam ** c[i + 1]
            return np.sqrt(s)
        if kind == 5:                                   # Cauchy
            s = np.full_like(lam, c[0] if c else 0.0)
            for i in range(1, len(c) - 1, 2):
                s = s + c[i] * lam ** c[i + 1]
            return s
        if kind == 6:                                   # Gases
            s = np.full_like(lam, c[0] if c else 0.0)
            for i in range(1, len(c) - 1, 2):
                s = s + c[i] / (c[i + 1] - lam ** -2)
            return 1.0 + s
    return None


def _floats(s) -> list[float]:
    out: list[float] = []
    for tok in str(s).split():
        try:
            out.append(float(tok))
        except ValueError:
            pass
    return out


def _tabulated(block: str, ncol: int) -> tuple[np.ndarray, ...]:
    """Parse a whitespace-separated tabulated block into ncol arrays."""
    rows: list[list[float]] = []
    for line in str(block).splitlines():
        parts = line.split()
        if len(parts) < ncol:
            continue
        try:
            rows.append([float(p) for p in parts[:ncol]])
        except ValueError:
            continue
    if not rows:
        return tuple(np.empty(0) for _ in range(ncol))
    a = np.asarray(rows, float)
    return tuple(a[:, i] for i in range(ncol))


def _page_series(page_yaml: dict) -> tuple[np.ndarray, np.ndarray | None, np.ndarray | None]:
    """Return (wavelength_um, n or None, k or None) for one data page."""
    lam_all: list[np.ndarray] = []
    n_all: list[np.ndarray | None] = []
    k_all: list[np.ndarray | None] = []

    for block in page_yaml.get("DATA", []) or []:
        if not isinstance(block, dict):
            continue
        kind = str(block.get("type", "")).strip()
        data = block.get("data", "")

        if kind == "tabulated nk":
            lam, n, k = _tabulated(data, 3)
            if lam.size:
                lam_all.append(lam); n_all.append(n); k_all.append(k)
        elif kind == "tabulated n":
            lam, n = _tabulated(data, 2)
            if lam.size:
                lam_all.append(lam); n_all.append(n); k_all.append(None)
        elif kind == "tabulated k":
            lam, k = _tabulated(data, 2)
            if lam.size:
                lam_all.append(lam); n_all.append(None); k_all.append(k)
        elif kind.startswith("formula"):
            m = re.match(r"formula\s+(\d+)", kind)
            if not m:
                continue
            f = int(m.group(1))
            if f not in (1, 2, 3, 4, 5, 6):
                continue                      # 7/8/9 deliberately skipped
            # formula blocks carry `coefficients:` (NOT `data:`, which is what
            # the tabulated blocks use)
            coef = _floats(block.get("coefficients", ""))
            rng = _floats(block.get("wavelength_range", ""))
            if len(coef) < 1 or len(rng) < 2 or not (rng[1] > rng[0] > 0):
                continue
            lam = np.logspace(np.log10(rng[0]), np.log10(rng[1]), N_GRID)
            n = _eval_formula(f, coef, lam)
            if n is None:
                continue
            good = np.isfinite(n) & (n > 0) & (n < 100)
            if good.sum() < 5:
                continue
            lam_all.append(lam[good]); n_all.append(n[good]); k_all.append(None)

    if not lam_all:
        return np.empty(0), None, None

    lam = np.concatenate(lam_all)
    def _stack(parts):
        if all(p is None for p in parts):
            return None
        out = []
        for p, L in zip(parts, lam_all):
            out.append(p if p is not None else np.full(L.size, np.nan))
        return np.concatenate(out)
    return lam, _stack(n_all), _stack(k_all)


# ---------------------------------------------------------------------------
# Catalogue walk
# ---------------------------------------------------------------------------
def _walk_catalog(path: str):
    """Yield (shelf, shelf_name, divider, book, book_name, page, page_name, datafile)."""
    with open(path, "r", errors="replace") as fh:
        cat = yaml.safe_load(fh)
    for shelf_entry in cat or []:
        if not isinstance(shelf_entry, dict) or "SHELF" not in shelf_entry:
            continue
        shelf = str(shelf_entry["SHELF"])
        shelf_name = str(shelf_entry.get("name", shelf))
        divider = ""
        for book_entry in shelf_entry.get("content", []) or []:
            if not isinstance(book_entry, dict):
                continue
            if "DIVIDER" in book_entry:
                divider = str(book_entry["DIVIDER"])
                continue
            if "BOOK" not in book_entry:
                continue
            book = str(book_entry["BOOK"])
            book_name = str(book_entry.get("name", book))
            for page_entry in book_entry.get("content", []) or []:
                if not isinstance(page_entry, dict) or "PAGE" not in page_entry:
                    continue
                yield (shelf, shelf_name, divider, book, book_name,
                       str(page_entry["PAGE"]), str(page_entry.get("name", "")),
                       str(page_entry.get("data", "")))


def harvest_refractiveindex() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(_CATALOG):
        raise FileNotFoundError(
            f"Raw database missing at {_DB}. Download+unzip once with:\n"
            f'  curl -sL "{_ZIP_URL}" -o {RAW}/rii.zip && unzip -o {RAW}/rii.zip -d {RAW}')

    rows: list[dict] = []
    ent: dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov, doi):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=h_txt, relation_text=rtxt, tail_text=t_txt,
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov, year="", doi=doi))

    mat_done: set[str] = set()
    n_pages = n_used = n_events = 0

    for (shelf, shelf_name, divider, book, book_name,
         page, page_name, datafile) in _walk_catalog(_CATALOG):
        n_pages += 1
        fpath = os.path.join(_DB, "data", datafile)
        if not os.path.exists(fpath):
            continue
        try:
            with open(fpath, "r", errors="replace") as fh:
                pg = yaml.safe_load(fh)
        except Exception:
            continue
        if not isinstance(pg, dict):
            continue

        lam_um, n_arr, k_arr = _page_series(pg)
        if lam_um.size == 0:
            continue
        n_used += 1

        # Material identity is NOT at the same catalogue level on every shelf.
        # On main/organic/other, BOOK is the material (Ag, SiO2) and PAGE is one
        # literature dataset for it.  On the supplier shelves, BOOK is the
        # manufacturer's catalogue ("SCHOTT-optical") and PAGE is the actual
        # glass grade ("N-BK7"), so the material is the PAGE.
        supplier_shelf = shelf in ("specs", "glass", "popular_glass", "3d")
        # Dataset key = the DATA FILE PATH, which is unique by construction.
        # Neither the PAGE id nor the file stem alone is safe: several books
        # reuse one PAGE id across files (BaGa4S7 Badikov-alpha/-beta/-gamma,
        # the three principal indices of a biaxial crystal), and one book can
        # span two directories with identical stems (H2O and D2O both have a
        # nk/Kedenburg.yml). Either would merge physically distinct datasets.
        ds_slug = _slug(os.path.splitext(datafile)[0], maxlen=100) or _slug(page)
        if supplier_shelf:
            m_id = f"mat:{ds_slug}"
            m_txt = f"{_TAG_RE.sub('', page_name).strip() or page}"
        else:
            m_id = f"mat:{_slug(book)}"
            m_txt = _TAG_RE.sub("", book_name).strip() or book
        prov = f"refractiveindex#{datafile}"
        doi = _doi_from_refs(pg.get("REFERENCES", ""))

        # ---- unconditional material facts -----------------------------------
        if m_id not in mat_done:
            mat_done.add(m_id)
            if supplier_shelf:
                maker = re.sub(r"[_-]?optical$", "", book, flags=re.I)
                if maker:
                    emit(m_id, m_txt, "Material", "supplied_by", "supplied by",
                         f"class:{_slug(maker)}", maker, "Class", prov, doi)
            emit(m_id, m_txt, "Material", "belongs_to_shelf", "belongs to shelf",
                 f"class:{_slug(shelf)}", _TAG_RE.sub("", shelf_name).strip() or shelf,
                 "Class", prov, doi)
            div = _TAG_RE.sub("", divider).strip()
            if div and div.lower() not in ("research data", ""):
                emit(m_id, m_txt, "Material",
                     "has_material_family", "has material family",
                     f"class:{_slug(div)}", div, "Class", prov, doi)

        # ---- per-(property, wavelength band) measurement events -------------
        lam_nm = lam_um * 1000.0
        # Key the dataset on the DATA FILE, not on the PAGE id: several books
        # reuse one PAGE id across distinct files (e.g. BaGa4S7 Badikov-alpha /
        # -beta / -gamma, the three principal indices of a biaxial crystal).
        # Slugging the PAGE id would merge those physically distinct datasets
        # onto one measurement node; the file stem is unique within a book.
        page_slug = ds_slug

        for prop, arr, edges, unit, unit_txt, short in (
            ("refractive_index", n_arr, _N_EDGES, "", "", "n"),
            ("extinction_coefficient", k_arr, _K_EDGES, "", "", "k"),
        ):
            if arr is None:
                continue
            for lo, hi in zip(_WL_EDGES[:-1], _WL_EDGES[1:]):
                sel = (lam_nm >= lo) & (lam_nm < hi) & np.isfinite(arr)
                if not sel.any():
                    continue
                val = float(np.median(arr[sel]))
                vb = _bin(prop, val, edges, unit, unit_txt)
                wb = _bin("wavelength", (lo + min(hi, lam_nm[sel].max())) / 2.0
                          if hi == math.inf else (lo + hi) / 2.0,
                          _WL_EDGES, "nm", "nm")
                if vb is None or wb is None:
                    continue
                n_events += 1
                ev_id = (f"meas:rii_{_slug(book)}_{page_slug}_{short}"  # noqa: E501
                         f"_{_num_slug(lo)}_{_num_slug(hi)}nm")
                ev_txt = (f"{prop.replace('_', ' ')} of {m_txt} "
                          f"({page_name or page}), {_num_txt(lo)}-{_num_txt(hi)} nm")

                emit(m_id, m_txt, "Material", "has_measurement", "has measurement",
                     ev_id, ev_txt, "Measurement", prov, doi)
                emit(ev_id, ev_txt, "Measurement",
                     "measures_property", "measures property",
                     f"class:{prop}", prop.replace("_", " "), "Class", prov, doi)
                emit(ev_id, ev_txt, "Measurement",
                     "at_wavelength_bin", "at wavelength bin",
                     wb[0], wb[1], "Bin", prov, doi)
                emit(ev_id, ev_txt, "Measurement", "has_value_bin", "has value bin",
                     vb[0], vb[1], "Bin", prov, doi)
                # On supplier shelves the PAGE *is* the material, so a
                # "from dataset" edge would just restate the material node.
                if not supplier_shelf:
                    emit(ev_id, ev_txt, "Measurement", "from_dataset", "from dataset",
                         f"class:{page_slug}", page_name or page, "Class", prov, doi)

    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain",
        "provenance", "year", "doi"]).drop_duplicates()
    # A handful of data files are listed twice in catalog-nk.yml under different
    # display names. That yields rows with identical (h, r, t) AND identical
    # provenance, differing only in the human-readable text -> the same fact
    # asserted twice by one source record. Collapse those, while still keeping
    # genuine repeats of a fact that come from DIFFERENT source records.
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id", "provenance"])
    assert len(df) > 0, "no triples built"
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)

    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()),
                 columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[refractiveindex] catalog pages={n_pages} usable={n_used} "
          f"materials={len(mat_done)} events={n_events}")
    print(f"  triples={len(df)} entities={len(ent)} relations={len(rels)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_refractiveindex()
