"""Phase 0 -- NOAA/NCEI + SWPC space-weather event catalogs (solar flares,
geomagnetic storms, solar energetic-particle events).

Sources (all NOAA, all fetched live by this script, cached under data/raw/noaa_spaceweather/)
-----------------------------------------------------------------------------------------------
1. GOES X-ray flare event lists (XRS reports), 1975-2017:
     https://www.ngdc.noaa.gov/stp/space-weather/solar-data/solar-features/
         solar-flares/x-rays/goes/xrs/goes-xrs-report_<YYYY>.txt
   Fixed-width format documented in the same directory's
   documentation/miscellaneous/software/xraydatareports.pro
   (data code 31 / station 777, yymmdd, start/end/max times, X-ray class letter
   at col 60 + intensity 10-99 at cols 62-63, integrated flux E7.1 at cols
   73-80, NOAA/USAF sunspot region number I5 at cols 81-85).

2. Daily/3-hourly Kp and ap planetary geomagnetic indices, 1932-2018:
     https://www.ngdc.noaa.gov/stp/space-weather/geomagnetic-data/INDICES/KP_AP/<YYYY>
   Fixed-width wdc format documented in .../KP_AP/kp_ap.fmt
   (cols 1-6 yymmdd, cols 13-28 eight 2-digit Kp codes in thirds -- code 47
   means Kp 4 2/3 i.e. 5-, cols 32-55 eight 3-digit ap values).
   Geomagnetic STORM EVENTS are derived here, not copied: a storm is a maximal
   run of consecutive UTC days whose daily maximum Kp reaches at least 5-
   (Kp code >= 47), i.e. the NOAA G1 "minor storm" threshold on the NOAA Space
   Weather G-scale (G1 corresponds to Kp=5).  This derivation is stated in the
   report; the underlying index values are NOAA-served.

3. SWPC "Solar Proton Events Affecting the Earth Environment, 1976-present"
   (the canonical SEP/proton-event list), served by NCEI:
     https://www.ngdc.noaa.gov/stp/space-weather/interplanetary-data/
         solar-proton-events/SEP%20page%20code.html
   One HTML table row per proton event: begin/maximum times, >10 MeV peak
   proton flux in pfu, NOAA active region, associated flare class, CME linear
   speed.

License (VERIFIED)
------------------
NOAA/NCEI/SWPC data are US Government works, public domain under 17 U.S.C.
paragraph 105.  The Kp/ap format file kp_ap.fmt states verbatim: "The National
Geophysical Data Center provides the observations here with no restrictions on
their use."  (Kp/ap are produced by GFZ Potsdam and mirrored by NCEI with that
statement; modern GFZ Kp is CC-BY-4.0, so either way redistribution of derived
data is permitted.)  Registry license string: "US-Gov-PD".

What the triples encode
-----------------------
  sw:flr_20031104_1929  --has_goes_class-->          class:goesclass/x2.8
  sw:flr_20031104_1929  --originated_at-->           ar:10486
  sw:flr_20031104_1929  --has_integrated_flux_bin--> bin:flare_integrated_flux_*_j_m2
  sw:flr_20031104_1929  --has_duration_bin-->        bin:flare_duration_*_min
  sw:flr_20031104_1929  --occurred_in_year-->        year:2003
  sw:gst_20031120       --has_kp_max_bin-->          bin:kp_max_*
  sw:gst_20031120       --has_ap_max_bin-->          bin:ap_max_*
  sw:gst_20031120       --has_duration_bin-->        bin:storm_duration_*_days
  sw:gst_20031120       --occurred_in_year-->        year:2003
  sw:sep_20031102_1105  --has_peak_flux_bin-->       bin:sep_peak_flux_10mev_*_pfu
  sw:sep_20031102_1105  --originated_at-->           ar:10486
  sw:sep_20031102_1105  --associated_flare_class-->  class:goesclass/x2.8
  sw:sep_20031102_1105  --has_cme_speed_bin-->       bin:cme_linear_speed_*_km_s
  sw:sep_20031102_1105  --occurred_in_year-->        year:2003

The three event types share ActiveRegion, goesclass and Year nodes, which is
what makes this one KG rather than three tables.

Binning
-------
QUARTILES (4 bins) per property over this KG's own distribution, deterministic:
flare integrated flux (J/m^2), flare duration (min), storm max Kp, storm max
3-hourly ap, storm duration (days), SEP >10 MeV peak flux (pfu), CME linear
speed (km/s).  Bin edges are deduplicated; a property is only binned if >= 2
distinct edges survive.  GOES class itself is NOT binned -- it is already
NOAA's own categorical intensity scale, kept as class:goesclass/<letter><n.n>.

No reification: every property here is an unconditional attribute of a single
event (one instrument chain per catalog, no per-analysis disagreement), so
plain triples are correct per harvest conventions section 4.

provenance / year / doi
-----------------------
provenance = "xrs/goes-xrs-report_<YYYY>.txt#L<n>" | "kp_ap/<YYYY>#<start date>"
             | "sep#<begin timestamp>".
year       = the event's own UTC year, read from the record.  Never fabricated.
doi        = "" everywhere -- NCEI assigns no DOI to these event-list products.

Additive contract: writes only under data/{raw,processed}/noaa_spaceweather/.

Run:
    python -m data_pipeline.harvest_noaa_spaceweather
"""
from __future__ import annotations

import html as _html
import os
import re
import shutil
import subprocess
import time
import urllib.request
from datetime import date, timedelta

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "noaa_spaceweather")
PROC = os.path.join(DATA_ROOT, "processed", "noaa_spaceweather")

SOURCE_DOMAIN = "noaa_spaceweather"

XRS_BASE = ("https://www.ngdc.noaa.gov/stp/space-weather/solar-data/"
            "solar-features/solar-flares/x-rays/goes/xrs")
KP_BASE = ("https://www.ngdc.noaa.gov/stp/space-weather/geomagnetic-data/"
           "INDICES/KP_AP")
SEP_URL = ("https://www.ngdc.noaa.gov/stp/space-weather/interplanetary-data/"
           "solar-proton-events/SEP%20page%20code.html")

XRS_YEARS = list(range(1975, 2017))          # goes-xrs-report_<Y>.txt
XRS_EXTRA = ["goes-xrs-report_2016.txt", "goes-xrs-report_2017-ytd.txt"]
KP_YEARS = list(range(1932, 2019))           # KP_AP/<Y>

STORM_KP_CODE = 47   # Kp >= 5-  (NOAA G1 minor-storm threshold, Kp=5)

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]


# ---------------------------------------------------------------- fetch/cache
def _download(url: str, dest: str) -> None:
    tmp = dest + ".part"
    if shutil.which("curl"):
        rc = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "300",
                             "-o", tmp, url], capture_output=True, text=True)
        if rc.returncode != 0:
            raise RuntimeError(f"curl failed for {url}: {rc.stderr.strip()}")
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
        with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as fh:
            shutil.copyfileobj(r, fh)
    os.replace(tmp, dest)


def _get(url: str, cache: str) -> str:
    fn = os.path.join(RAW, cache)
    os.makedirs(os.path.dirname(fn), exist_ok=True)
    if not os.path.exists(fn):
        for attempt in range(4):
            try:
                _download(url, fn)
                break
            except Exception as ex:
                if attempt == 3:
                    raise
                print(f"  retry {attempt + 1} on {url}: {ex}", flush=True)
                time.sleep(3 * (attempt + 1))
        time.sleep(0.05)
    with open(fn, "rb") as fh:
        return fh.read().decode("latin-1")


def _num(v):
    try:
        f = float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _fmt(x: float) -> str:
    return f"{x:.4g}"


# ---------------------------------------------------------------- quartiles
def quartile_edges(vals: list[float]) -> list[float] | None:
    s = pd.Series(vals, dtype="float64").dropna()
    if len(s) < 8:
        return None
    e = sorted(set(s.quantile([0.0, 0.25, 0.5, 0.75, 1.0]).tolist()))
    return e if len(e) >= 2 else None


def pick(edges: list[float], v: float) -> tuple[float, float]:
    for lo, hi in zip(edges, edges[1:]):
        if lo <= v <= hi:
            return lo, hi
    return (edges[0], edges[1]) if v < edges[0] else (edges[-2], edges[-1])


# ---------------------------------------------------------------- parse: XRS
def parse_xrs(fname: str, text: str) -> list[dict]:
    """One dict per flare line of a goes-xrs-report file (fixed width, see
    xraydatareports.pro columns quoted in the module docstring)."""
    out = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if len(line) < 63 or not line.startswith("31777"):
            continue
        try:
            yy, mm, dd = int(line[5:7]), int(line[7:9]), int(line[9:11])
        except ValueError:
            continue
        year = 1900 + yy if yy >= 70 else 2000 + yy
        try:
            d = date(year, mm, dd)
        except ValueError:
            continue
        letter = line[59:60].strip().upper()
        if letter not in ("A", "B", "C", "M", "X"):
            continue
        inten = _num(line[61:63])
        klass = f"{letter}{inten / 10.0:.1f}" if inten else letter

        def hhmm(a, b):
            t = line[a:b].strip()
            if not re.fullmatch(r"\d{4}", t):
                return None
            h, m = int(t[:2]), int(t[2:])
            return h * 60 + m if h < 24 and m < 60 else None

        start, end = hhmm(13, 17), hhmm(18, 22)
        dur = None
        if start is not None and end is not None:
            dur = end - start if end >= start else end + 1440 - start
            if not (0 < dur <= 1440):
                dur = None
        flux = _num(line[72:80]) if len(line) >= 73 else None
        if flux is not None and flux <= 0:
            flux = None
        region = line[80:85].strip() if len(line) >= 81 else ""
        region = region if re.fullmatch(r"\d{1,5}", region) and int(region) > 0 else None
        stxt = line[13:17].strip()
        out.append(dict(date=d, start=stxt if re.fullmatch(r"\d{4}", stxt) else "0000",
                        klass=klass, dur=dur, flux=flux, region=region,
                        prov=f"xrs/{fname}#L{lineno}"))
    return out


# ---------------------------------------------------------------- parse: Kp
def parse_kp(year: int, text: str) -> list[dict]:
    """One dict per day of a KP_AP/<year> wdc file: max Kp code, max ap."""
    out = []
    for line in text.splitlines():
        if len(line) < 55:
            continue
        try:
            yy, mm, dd = int(line[0:2]), int(line[2:4]), int(line[4:6])
        except ValueError:
            continue
        fy = year if (year % 100) == yy else None
        if fy is None:
            continue
        try:
            d = date(fy, mm, dd)
        except ValueError:
            continue
        kps = [int(line[12 + 2 * i:14 + 2 * i]) for i in range(8)
               if line[12 + 2 * i:14 + 2 * i].strip().isdigit()]
        aps = [int(line[31 + 3 * i:34 + 3 * i]) for i in range(8)
               if line[31 + 3 * i:34 + 3 * i].strip().isdigit()]
        if len(kps) != 8:
            continue
        out.append(dict(date=d, kp_max=max(kps), ap_max=max(aps) if aps else None,
                        year=fy))
    return out


def kp_value(code: int) -> float:
    """Kp code in thirds (e.g. 47 = 4 2/3 = 5-) -> float value."""
    return code // 10 + {0: 0.0, 3: 1 / 3, 7: 2 / 3}[code % 10]


def kp_name(code: int) -> str:
    """Kp code -> conventional notation: 47 -> '5-', 50 -> '5o', 53 -> '5+'."""
    k, t = code // 10, code % 10
    return {0: f"{k}o", 3: f"{k}+", 7: f"{k + 1}-"}[t]


# ---------------------------------------------------------------- parse: SEP
_TAG = re.compile(r"<[^>]+>")
_FLARE_CLASS = re.compile(r"^([ABCMX])\s?(\d{1,2}(?:\.\d)?)?")


def parse_sep(text: str) -> list[dict]:
    rows = re.findall(r"<tr.*?</tr>", text, re.S)
    out = []
    groups: list[list[str]] = []
    for r in rows:
        cells = [_html.unescape(_TAG.sub("", c)).strip()
                 for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
        if len(cells) < 6:
            continue  # header or malformed
        # a handful of <tr>s pack two 10-column events into one row
        if len(cells) % 10 == 0:
            groups += [cells[i:i + 10] for i in range(0, len(cells), 10)]
        else:
            groups.append(cells)
    for cells in groups:
        m = re.match(r"(\d{4})\s+(\d{1,2})/(\d{1,2})\s+(\d{4})", cells[0])
        if not m:
            continue
        y, mo, dd, t = int(m[1]), int(m[2]), int(m[3]), m[4]
        try:
            d = date(y, mo, dd)
        except ValueError:
            continue
        flux = _num(cells[2])
        region = cells[3].strip()
        region = region if re.fullmatch(r"\d{1,5}", region) else None
        fm = _FLARE_CLASS.match(cells[5].strip().upper())
        klass = None
        if fm and fm[2]:
            klass = f"{fm[1]}{float(fm[2]):.1f}"
        elif fm and fm[1] in ("B", "C", "M", "X") and cells[5].strip().upper() != "N/A":
            klass = fm[1]
        speed = None
        if len(cells) > 8:  # e.g. "1336 km/s" or "N/A"
            sm = re.match(r"([\d,]+(?:\.\d+)?)\s*km/s", cells[8].replace("\r", " "))
            speed = _num(sm[1]) if sm else None
        out.append(dict(date=d, time=t, flux=flux, region=region, klass=klass,
                        speed=speed, year=y,
                        prov=f"sep#{d.isoformat()}T{t}"))
    return out


# ---------------------------------------------------------------- build
def harvest_noaa_spaceweather() -> pd.DataFrame:
    os.makedirs(RAW, exist_ok=True)

    # ---------- download + parse ---------------------------------------
    flares: list[dict] = []
    xrs_files = [f"goes-xrs-report_{y}.txt" for y in XRS_YEARS] + XRS_EXTRA
    xrs_files = sorted(set(xrs_files))
    for fn in xrs_files:
        txt = _get(f"{XRS_BASE}/{fn}", f"xrs/{fn}")
        flares += parse_xrs(fn, txt)
    print(f"[noaa_spaceweather] {len(flares):,} GOES X-ray flares "
          f"from {len(xrs_files)} yearly reports")

    days: list[dict] = []
    for y in KP_YEARS:
        txt = _get(f"{KP_BASE}/{y}", f"kp_ap/{y}.txt")
        days += parse_kp(y, txt)
    days.sort(key=lambda d: d["date"])
    print(f"[noaa_spaceweather] {len(days):,} daily Kp/ap records "
          f"({days[0]['date']} .. {days[-1]['date']})")

    # derive storm events: maximal runs of consecutive days with Kp >= 5-
    storms: list[dict] = []
    cur: list[dict] = []
    prev: date | None = None
    for rec in days:
        stormy = rec["kp_max"] >= STORM_KP_CODE
        if stormy and cur and prev is not None and (rec["date"] - prev).days == 1:
            cur.append(rec)
        elif stormy:
            if cur:
                storms.append(_close_storm(cur))
            cur = [rec]
        else:
            if cur:
                storms.append(_close_storm(cur))
            cur = []
        prev = rec["date"]
    if cur:
        storms.append(_close_storm(cur))
    print(f"[noaa_spaceweather] {len(storms):,} geomagnetic storm events "
          f"(runs of days with max Kp >= 5-)")

    sep_txt = _get(SEP_URL, "sep/sep_page.html")
    seps = parse_sep(sep_txt)
    print(f"[noaa_spaceweather] {len(seps):,} solar proton events")
    assert flares and storms and seps, "a source came back empty -- refusing to ship partial silently"

    # ---------- quartile edges -----------------------------------------
    edges = {
        "flare_flux": quartile_edges([f["flux"] for f in flares if f["flux"]]),
        "flare_dur": quartile_edges([float(f["dur"]) for f in flares
                                     if f["dur"] is not None]),
        "kp_max": quartile_edges([kp_value(s["kp_max"]) for s in storms]),
        "ap_max": quartile_edges([float(s["ap_max"]) for s in storms
                                  if s["ap_max"] is not None]),
        "storm_dur": quartile_edges([float(s["ndays"]) for s in storms]),
        "sep_flux": quartile_edges([s["flux"] for s in seps if s["flux"]]),
        "cme_speed": quartile_edges([s["speed"] for s in seps if s["speed"]]),
    }
    for k, e in edges.items():
        print(f"  quartile edges {k}: "
              + (", ".join(_fmt(x) for x in e) if e else "DEGENERATE -> skipped"))

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}
    rows: list[tuple] = []

    def node(eid, text, etype):
        if eid in ent_type and ent_type[eid] != etype:
            raise AssertionError(f"id {eid} claimed by {ent_type[eid]} and {etype}")
        ent_text.setdefault(eid, text)
        ent_type.setdefault(eid, etype)
        return eid

    def add(h, r, rtx, t, prov, year):
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, ent_text[h], rtx, ent_text[t],
                     ent_type[h], ent_type[t], SOURCE_DOMAIN, prov, year, ""))

    def bin_node(prop, unit_slug, unit_text, v):
        e = edges.get(prop)
        if e is None or v is None:
            return None
        lo, hi = pick(e, v)
        bid = f"bin:{prop}_{_fmt(lo)}_{_fmt(hi)}" + (f"_{unit_slug}" if unit_slug else "")
        txt = f"{_fmt(lo)}-{_fmt(hi)} {unit_text}".strip()
        return node(bid, txt, "Bin")

    def year_node(y):
        return node(f"year:{y}", str(y), "Year")

    def ar_node(region):
        return node(f"ar:{int(region)}", f"NOAA active region {int(region)}",
                    "ActiveRegion")

    def class_node(klass):
        return node(f"class:goesclass/{klass.lower()}", klass, "Class")

    # ---------- emit: flares -------------------------------------------
    seen_ids: dict[str, int] = {}
    for f in flares:
        base = f"sw:flr_{f['date'].strftime('%Y%m%d')}_{f['start']}"
        n = seen_ids.get(base, 0)
        seen_ids[base] = n + 1
        fid = base if n == 0 else f"{base}_{n + 1}"
        y = f["date"].year
        node(fid, f"GOES X-ray flare {f['date'].isoformat()} "
                  f"{f['start'][:2]}:{f['start'][2:]} UT", "FlareEvent")
        add(fid, "has_goes_class", "has goes class",
            class_node(f["klass"]), f["prov"], y)
        add(fid, "occurred_in_year", "occurred in year",
            year_node(y), f["prov"], y)
        if f["region"]:
            add(fid, "originated_at", "originated at",
                ar_node(f["region"]), f["prov"], y)
        b = bin_node("flare_flux", "j_m2", "J/m2", f["flux"])
        if b:
            add(fid, "has_integrated_flux_bin", "has integrated flux bin",
                b, f["prov"], y)
        b = bin_node("flare_dur", "min", "min",
                     float(f["dur"]) if f["dur"] is not None else None)
        if b:
            add(fid, "has_duration_bin", "has duration bin", b, f["prov"], y)

    # ---------- emit: storms -------------------------------------------
    for s in storms:
        sid = node(f"sw:gst_{s['start'].strftime('%Y%m%d')}",
                   f"geomagnetic storm {s['start'].isoformat()} to "
                   f"{s['end'].isoformat()} (max Kp {kp_name(s['kp_max'])})",
                   "GeomagneticStorm")
        y = s["start"].year
        prov = f"kp_ap/{y}#{s['start'].strftime('%Y%m%d')}"
        add(sid, "occurred_in_year", "occurred in year", year_node(y), prov, y)
        b = bin_node("kp_max", "", "Kp", kp_value(s["kp_max"]))
        if b:
            add(sid, "has_kp_max_bin", "has kp max bin", b, prov, y)
        b = bin_node("ap_max", "nt", "nT (2 nT units)",
                     float(s["ap_max"]) if s["ap_max"] is not None else None)
        if b:
            add(sid, "has_ap_max_bin", "has ap max bin", b, prov, y)
        b = bin_node("storm_dur", "days", "days", float(s["ndays"]))
        if b:
            add(sid, "has_duration_bin", "has duration bin", b, prov, y)

    # ---------- emit: SEP events ---------------------------------------
    for s in seps:
        base = f"sw:sep_{s['date'].strftime('%Y%m%d')}_{s['time']}"
        n = seen_ids.get(base, 0)
        seen_ids[base] = n + 1
        sid = base if n == 0 else f"{base}_{n + 1}"
        node(sid, f"solar proton event beginning {s['date'].isoformat()} "
                  f"{s['time'][:2]}:{s['time'][2:]} UT", "SepEvent")
        y = s["year"]
        add(sid, "occurred_in_year", "occurred in year", year_node(y),
            s["prov"], y)
        b = bin_node("sep_flux", "pfu", "pfu (>10 MeV)", s["flux"])
        if b:
            add(sid, "has_peak_flux_bin", "has peak flux bin", b, s["prov"], y)
        if s["region"]:
            add(sid, "originated_at", "originated at", ar_node(s["region"]),
                s["prov"], y)
        if s["klass"] and len(s["klass"]) > 1:
            add(sid, "associated_flare_class", "associated flare class",
                class_node(s["klass"]), s["prov"], y)
        b = bin_node("cme_speed", "km_s", "km/s", s["speed"])
        if b:
            add(sid, "has_cme_speed_bin", "has cme speed bin", b, s["prov"], y)

    # ---------- frames --------------------------------------------------
    triples = pd.DataFrame(rows, columns=COLS)
    triples["year"] = triples["year"].astype("Int64")
    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates().reset_index(drop=True)

    used = set(triples.head_id) | set(triples.tail_id)
    ents = pd.DataFrame([(e, ent_text[e], ent_type[e]) for e in sorted(used)],
                        columns=["id", "text", "type"])
    rels = pd.DataFrame(sorted(rel_text.items()),
                        columns=["relation_id", "relation_text"])
    rels = rels[rels.relation_id.isin(set(triples.relation_id))].reset_index(drop=True)

    os.makedirs(PROC, exist_ok=True)
    triples.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[noaa_spaceweather] {len(triples):,} triples | {len(ents):,} "
          f"entities | {len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:26s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:16s} {n:,}")
    return triples


def _close_storm(run: list[dict]) -> dict:
    aps = [r["ap_max"] for r in run if r["ap_max"] is not None]
    return dict(start=run[0]["date"], end=run[-1]["date"], ndays=len(run),
                kp_max=max(r["kp_max"] for r in run),
                ap_max=max(aps) if aps else None)


if __name__ == "__main__":
    harvest_noaa_spaceweather()
