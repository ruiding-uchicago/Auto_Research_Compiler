#!/usr/bin/env python3
"""Fetch the three 2-D materials sources ONCE and freeze them into `data/`.

WHY A FETCHER AND NOT A CLIENT
------------------------------
`materials_gate` promises this lane runs offline, and every result record here is
content-addressed. A library that called a web service at run time would break both: the
same `sheet_code` would mean different things on two different days, and a study rerun
would fail whenever a Danish web server was down. So the network is touched exactly once,
by this tool, run by hand, and what it writes is data in the repository with a URL, a
fetch date and a sha256 next to it.

WHAT EACH SOURCE ACTUALLY SERVES, MEASURED ON THE FETCH DATE
------------------------------------------------------------
  2dmatpedia   `optimade.2dmatpedia.org/v1/structures`, 6,351 structures. NOTE THE SCHEME:
               https on that host returns `TLS connect error: wrong version number` -- the
               listener is plain HTTP behind a 443 port that is not speaking TLS -- so the
               fetch is over http and that is recorded rather than hidden. The canonical
               static host `www.2dmatpedia.org` is 503 and the OPTIMADE mirror is the live
               route to the same database. Ships lattice, cartesian sites, and a PBE gap in
               `_twodmatpedia_band_gap`. It ships no effective mass; that is not a gap in
               this fetch, it is a property 2DMatPedia never computed.

  mc2d         `optimade.materialscloud.org/main/mc2d`, 2,683 structures, over https.
               Ships lattice, cartesian sites, the international space-group number, and a
               `_mcloud_band_gap` that is null for most rows.

  c2db         `c2db.fysik.dtu.dk`. Not OPTIMADE and not a file download: a bottle app with
               a server-side session. Three things had to be discovered to scrape it and
               all three are load-bearing --

                 1. The landing page shows "9706 rows out of 17001". The default view
                    carries an energy-above-hull filter of [0.0, 0.2] eV/atom. Submitting
                    the whole search form with both bounds EMPTY clears it and returns all
                    17,001. Fetching the default view would have silently dropped 43 % of
                    the database, and nothing in the response says so. The form is submitted
                    ONCE and the cleared filter then lives in the session: re-sending the
                    form fields alongside `page=K` is a new search and silently rewinds to
                    row 1, which is a scrape that fetches page 1 six hundred times and
                    reports success.
                 2. `/table?sid=N&toggle=COLUMN` adds a column to the view for that session.
                    The six default columns do not include an effective mass; the 83
                    toggleable ones do -- `emass_cbm`, `emass_vbm`, `efermi`, `gap_hse`,
                    `gap_gw`, `pointgroup`, `number`, `lgnum`. Toggling them on first is
                    what turns 681 cheap page requests into the whole band-parameter table.
                 3. The per-material page carries more (the CBM crystal coordinates, which
                    is what a valley degeneracy would need) but weighs 3.0 MB because the
                    band-structure plots are inlined as base64. 17,001 of those is 51 GB and
                    about five hours. The table route is 681 requests and 40 MB for the
                    columns that exist in both. What the table cannot give is recorded as
                    unknown downstream rather than guessed.

               There is no `workfunction` column, because for a semiconductor there is no
               such number. `efermi` is the PBE Fermi level referred to the vacuum level,
               so -efermi IS the work function wherever the material is a metal, and the
               shelf builder derives it there and only there.

USAGE
-----
    python3 tools/fetch_2d_sources.py all
    python3 tools/fetch_2d_sources.py 2dmatpedia mc2d c2db

Each source writes `data/<name>/<file>` plus `data/<name>/manifest.json`, and the manifest
carries the request URL template, the UTC fetch date, the row count and the sha256 of the
file exactly as written. Re-running overwrites; the sha256 is how you tell whether the
upstream moved.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

LANE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(LANE, "data")
USER_AGENT = os.environ.get("PHYSROUTE_USER_AGENT", "omniphysverifier-library-build/1.0")
RETRIES = 4


def _get(url: str, *, timeout: int = 120) -> bytes:
    """One request, with retries, a real user agent and transparent gzip.

    A scrape that dies on request 512 of 681 and leaves half a database behind is worse
    than one that never started, so every failure is retried with a widening backoff and
    only a persistent one is fatal.
    """
    last = None
    for attempt in range(RETRIES):
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                return raw
        except (urllib.error.URLError, OSError, TimeoutError) as error:   # noqa: PERF203
            last = error
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{url} failed after {RETRIES} attempts: {last}")


def _freeze(source: str, filename: str, text: str, manifest: dict) -> str:
    folder = os.path.join(DATA, source)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, filename)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    manifest = dict(manifest)
    manifest.update({
        "file": filename,
        "sha256": digest,
        "bytes": len(text.encode("utf-8")),
        "fetched_on": time.strftime("%Y-%m-%d", time.gmtime()),
        "fetched_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    })
    with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=1, sort_keys=True)
        handle.write("\n")
    print(f"  wrote {os.path.relpath(path, LANE)}  "
          f"{manifest['bytes'] / 1e6:.1f} MB  sha256 {digest[:16]}")
    return path


# ------------------------------------------------------------------------- OPTIMADE
def _optimade(base: str, page_limit: int) -> list[dict]:
    """Walk an OPTIMADE `/structures` feed to exhaustion.

    Paged by `links.next` where the server offers one and by an explicit offset where it
    does not, because the two implementations here disagree about that and a scrape that
    trusts only one of them stops after one page on the other.
    """
    url = f"{base}?page_limit={page_limit}"
    rows: list[dict] = []
    expected = None
    page = 0
    while url:
        payload = json.loads(_get(url).decode("utf-8"))
        meta = payload.get("meta") or {}
        if expected is None:
            expected = meta.get("data_returned") or meta.get("data_available")
        batch = payload.get("data") or []
        rows.extend(batch)
        page += 1
        print(f"    page {page:4d}  +{len(batch):4d}  total {len(rows)}", flush=True)
        links = payload.get("links") or {}
        nxt = links.get("next")
        if isinstance(nxt, dict):
            nxt = nxt.get("href")
        if not batch:
            break
        if nxt:
            url = nxt
        elif meta.get("more_data_available"):
            url = f"{base}?page_limit={page_limit}&page_offset={len(rows)}"
        else:
            url = None
    if expected is not None and len(rows) != expected:
        raise RuntimeError(f"{base}: server declared {expected} rows, walked {len(rows)}")
    return rows


def _slim(entry: dict, extra_keys: tuple[str, ...]) -> dict:
    """The fields a sheet is built from, and nothing else.

    An OPTIMADE structure carries species definitions, assemblies, element ratios and a
    modification timestamp. None of that survives into a cell, and 9,000 copies of it is
    tens of megabytes of repository that no reader will ever open.
    """
    a = entry.get("attributes") or {}
    slim = {
        "id": entry.get("id"),
        "formula": a.get("chemical_formula_reduced") or a.get("chemical_formula_descriptive"),
        "formula_descriptive": a.get("chemical_formula_descriptive"),
        "lattice_vectors": a.get("lattice_vectors"),
        "cartesian_site_positions": a.get("cartesian_site_positions"),
        "species_at_sites": a.get("species_at_sites"),
        "nsites": a.get("nsites"),
        "nelements": a.get("nelements"),
        "elements": a.get("elements"),
        "dimension_types": a.get("dimension_types"),
        "nperiodic_dimensions": a.get("nperiodic_dimensions"),
    }
    for key in extra_keys:
        if key in a:
            slim[key] = a[key]
    return slim


def fetch_2dmatpedia() -> None:
    print("2dmatpedia (OPTIMADE mirror, plain HTTP -- see the module docstring)")
    base = "http://optimade.2dmatpedia.org/v1/structures"
    started = time.time()
    rows = _optimade(base, 500)
    slim = [_slim(row, ("_twodmatpedia_band_gap", "_twodmatpedia_chemsys")) for row in rows]
    text = "".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n"
                   for row in slim)
    _freeze("2dmatpedia", "optimade_structures.jsonl", text, {
        "database": "2DMatPedia",
        "endpoint": base,
        "request": f"{base}?page_limit=500 walked by links.next",
        "scheme_note": ("https on this host returns a TLS 'wrong version number' error; the "
                        "listener is plain HTTP. Fetched over http and recorded as such"),
        "records": len(slim),
        "seconds": round(time.time() - started, 1),
        "citation": ("J. Zhou et al., '2DMatPedia, an open computational database of "
                     "two-dimensional materials from top-down and bottom-up approaches', "
                     "Sci. Data 6, 86 (2019). doi:10.1038/s41597-019-0097-3"),
        "carries": "lattice, cartesian sites, PBE band gap. No effective mass of any kind.",
    })


def fetch_mc2d() -> None:
    print("mc2d (Materials Cloud OPTIMADE)")
    base = "https://optimade.materialscloud.org/main/mc2d/v1/structures"
    started = time.time()
    rows = _optimade(base, 500)
    slim = []
    for row in rows:
        item = _slim(row, ("_mcloud_band_gap",))
        a = row.get("attributes") or {}
        item["space_group_it_number"] = a.get("space_group_it_number")
        item["space_group_symbol_hermann_mauguin"] = a.get(
            "space_group_symbol_hermann_mauguin")
        slim.append(item)
    text = "".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n"
                   for row in slim)
    _freeze("mc2d", "optimade_structures.jsonl", text, {
        "database": "MC2D (Materials Cloud two-dimensional structure database)",
        "endpoint": base,
        "request": f"{base}?page_limit=500 walked by links.next",
        "records": len(slim),
        "seconds": round(time.time() - started, 1),
        "citation": ("N. Mounet et al., 'Two-dimensional materials from high-throughput "
                     "computational exfoliation of experimentally known compounds', "
                     "Nat. Nanotechnol. 13, 246 (2018). doi:10.1038/s41565-017-0035-5"),
        "carries": ("lattice, cartesian sites, international space-group number, a band gap "
                    "that is null for most rows"),
    })


# ----------------------------------------------------------------------------- C2DB
C2DB_BASE = "https://c2db.fysik.dtu.dk"

# The order here IS the column order of the scraped table: the six the view starts with,
# then the toggles in the order they are switched on.
C2DB_DEFAULT_COLUMNS = ("formula", "ehull", "hform", "gap", "is_magnetic", "layergroup")
C2DB_TOGGLE_COLUMNS = (
    "uid",            # C2DB UID -- the only stable identifier, and not shown by default
    "emass_cbm",      # CBM DOS effective mass (PBE), in m_e
    "emass_vbm",      # VBM DOS effective mass (PBE), in m_e
    "efermi",         # Fermi level wrt. vacuum (PBE), eV -- the work function of a metal
    "gap_hse",
    "gap_gw",
    "gap_dir",
    "pointgroup",
    "number",         # space-group number of the AA-stacked bulk
    "lgnum",          # layer-group number: the 2-D symmetry, which is the relevant one
    "dyn_stab",
    "natoms",
    "thickness",
    "area",
    "cbm",            # CBM wrt. vacuum (PBE), eV
    "vbm",            # VBM wrt. vacuum (PBE), eV
    "magstate",
    "label",          # which C2DB campaign the row came from
)
C2DB_COLUMNS = C2DB_DEFAULT_COLUMNS + C2DB_TOGGLE_COLUMNS
# Cleared energy-above-hull bounds. Without this the server returns 9,706 of 17,001 and
# says so only in a sentence of prose above the table.
C2DB_FORM = ("filter=&stoichiometry=&from_ehull=&to_ehull=&from_bg=&to_bg=&bg=gap"
             "&nspecies=&bravais_search=&is_magnetic=&dyn_stab=&label=")


def _c2db_rows(html: str) -> list[list[str]]:
    """Cells of every `<tr>` in a table page, in column order.

    Deliberately regex rather than a parser: this file may not import anything outside the
    standard library on any of the three interpreters that touch this lane, the markup is
    machine-generated and uniform, and every cell is a plain `<th scope="row">` wrapping one
    anchor. `html.parser` would work too and would be slower for no gain in robustness.
    """
    import html as html_module
    import re

    rows = []
    for block in re.findall(r'<tr style="transform: rotate\(0\);">(.*?)</tr>', html, re.S):
        cells = []
        for cell in re.findall(r'<th scope="row">(.*?)</th>', block, re.S):
            text = re.sub(r"<[^>]+>", "", cell)
            cells.append(re.sub(r"\s+", " ", html_module.unescape(text)).strip())
        if cells:
            rows.append(cells)
    return rows


def fetch_c2db() -> None:
    import re

    print("c2db (bottle app, session-scoped column toggles)")
    started = time.time()
    landing = _get(C2DB_BASE + "/").decode("utf-8", "replace")
    session = re.search(r'name="sid" value="(\d+)"', landing).group(1)
    print(f"    session {session}")

    for column in C2DB_TOGGLE_COLUMNS:
        _get(f"{C2DB_BASE}/table?sid={session}&toggle={column}")
    print(f"    toggled on {len(C2DB_TOGGLE_COLUMNS)} extra columns")

    first = _get(f"{C2DB_BASE}/table?sid={session}&{C2DB_FORM}&page=0").decode(
        "utf-8", "replace")
    counts = re.search(r"Found\s*(\d+)\s*rows out of\s*(\d+)",
                       re.sub(r"<[^>]+>", " ", first))
    shown, total = (int(counts.group(1)), int(counts.group(2))) if counts else (0, 0)
    if shown != total:
        raise RuntimeError(f"the hull filter did not clear: {shown} of {total} rows")
    # The header order the server actually rendered, checked against what was asked for.
    # A silent reorder would put an effective mass in the work-function column.
    header = re.findall(r'sort=([a-zA-Z0-9_]+)"', first)
    if header != list(C2DB_COLUMNS):
        raise RuntimeError(f"column order changed upstream: {header}")
    pages = max(int(x) for x in re.findall(r"page=(\d+)", first))
    print(f"    {total} rows, {pages + 1} pages")

    seen: set[str] = set()
    lines = []
    for page in range(pages + 1):
        # `page=` ONLY. Adding the form fields back would re-run the search and return
        # rows 1-25 again; see point 1 in the module docstring.
        html = (first if page == 0 else
                _get(f"{C2DB_BASE}/table?sid={session}&page={page}").decode(
                    "utf-8", "replace"))
        for cells in _c2db_rows(html):
            if len(cells) != len(C2DB_COLUMNS):
                raise RuntimeError(f"page {page}: {len(cells)} cells, expected "
                                   f"{len(C2DB_COLUMNS)}")
            uid = cells[C2DB_COLUMNS.index("uid")]
            if uid in seen:                      # paging is stable, but prove it
                continue
            seen.add(uid)
            lines.append("\t".join(cell.replace("\t", " ") for cell in cells))
        if page % 50 == 0 or page == pages:
            print(f"    page {page:4d}/{pages}  rows {len(lines)}", flush=True)
        time.sleep(0.05)

    if len(lines) != total:
        raise RuntimeError(f"walked {len(lines)} rows, server declared {total}")
    text = "\t".join(C2DB_COLUMNS) + "\n" + "\n".join(lines) + "\n"
    _freeze("c2db", "c2db_table.tsv", text, {
        "database": "C2DB (Computational 2D Materials Database)",
        "endpoint": C2DB_BASE,
        "request": (f"GET /table?sid=<session>&toggle=<column> for each of "
                    f"{len(C2DB_TOGGLE_COLUMNS)} columns; then once "
                    f"GET /table?sid=<session>&{C2DB_FORM} to clear the hull filter; then "
                    f"GET /table?sid=<session>&page=0..{pages}"),
        "columns": list(C2DB_COLUMNS),
        "records": len(lines),
        "rows_declared_by_server": total,
        "pages": pages + 1,
        "seconds": round(time.time() - started, 1),
        "hull_filter_note": ("the default view is filtered to energy above hull in "
                             "[0.0, 0.2] eV/atom and returns 9,706 of 17,001 rows. Both "
                             "bounds are submitted empty here, so this is the whole "
                             "database"),
        "precision_note": ("the table renders floats at three decimals, so an effective "
                           "mass here is 0.001 m_e precise. That is finer than the "
                           "functional-to-functional spread in the quantity itself"),
        "citation": ("S. Haastrup et al., 'The Computational 2D Materials Database: "
                     "high-throughput modeling and discovery of atomically thin crystals', "
                     "2D Mater. 5, 042002 (2018); M. N. Gjerding et al., 2D Mater. 8, "
                     "044002 (2021)"),
        "carries": ("emass_cbm, emass_vbm, efermi wrt vacuum, PBE/HSE/GW gaps, point group, "
                    "space-group number, layer-group number. It does NOT carry the CBM "
                    "crystal coordinates -- those exist only on the 3 MB per-material "
                    "pages -- so a valley degeneracy cannot be derived from this file"),
    })


SOURCES = {"2dmatpedia": fetch_2dmatpedia, "mc2d": fetch_mc2d, "c2db": fetch_c2db}


def main() -> None:
    wanted = sys.argv[1:] or ["all"]
    if wanted == ["all"]:
        wanted = list(SOURCES)
    unknown = [name for name in wanted if name not in SOURCES]
    if unknown:
        raise SystemExit(f"unknown source(s) {unknown}; known are {sorted(SOURCES)}")
    for name in wanted:
        SOURCES[name]()


if __name__ == "__main__":
    main()
