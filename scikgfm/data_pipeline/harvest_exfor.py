"""Phase 0 harvest — IAEA EXFOR experimental nuclear reaction data (id="exfor").

Source
------
The EXFOR Master File 2025, the IAEA/NRDC compilation of EXPERIMENTAL nuclear
reaction data (~25.8k ENTRYs / ~200k SUBENTs).

    download: https://nds.iaea.org/nrdc/exfor-master/exfor-2025/exfor-2025.zip
    (355 MB zip -> exfor-2025.txt, 2.22 GB, native EXFOR format)

    curl -sL "https://nds.iaea.org/nrdc/exfor-master/exfor-2025/exfor-2025.zip" \
         -o data/raw/exfor/exfor-2025.zip
    unzip -o data/raw/exfor/exfor-2025.zip -d data/raw/exfor/

License (READ from https://nds.iaea.org/nrdc/exfor-master/ "Terms of Use"):
    "When you redistribute it in the original or another form, or use it in a
     publication, indicate the version (e.g., EXFOR-2015) cite the EXFOR
     reference article (Nucl. Data Sheets 120 (2014)272).  The EXFOR Master
     File is distributed under the terms of the CC BY 4.0 license."
CC-BY-4.0, and the terms explicitly contemplate redistribution "in another
form" -- which is exactly what this KG is.

EXFOR FORMAT (fixed 80-column card image)
-----------------------------------------
    cols  1-11  keyword field (blank on continuation lines; col 11 = pointer)
    cols 12-66  content
    cols 67-79  record identification

    ENTRY <accnum> ... SUBENT <accnum||subnum> ... BIB ... ENDBIB
                       COMMON|NOCOMMON ... ENDCOMMON
                       DATA ... ENDDATA ... ENDSUBENT
    ENDENTRY

SUBENT xxxxx001 is the ENTRY HEADER: its BIB (INSTITUTE / REFERENCE / FACILITY
/ DETECTOR / METHOD / INC-SOURCE) applies to every data SUBENT of that ENTRY.
We inherit it and let each data SUBENT's own BIB override per keyword.

Numeric fields are 11 characters wide, 6 per line, and use the EXFOR shorthand
exponent: "2.60 -04" and "2.60-04" both mean 2.60e-4 (see _num).

REACTION IS PARSED, NEVER STORED AS A STRING  (the crux of this KG)
-------------------------------------------------------------------
    REACTION   (13-AL-27(N,G)13-AL-28,,SIG,,RAW)

is decomposed into  SF1(SF2)SF3,SF4,SF5,...  and turned into structured edges:

    target   SF1 = 13-AL-27   -> nuc:13_al_27
    incident SF2 = N          -> class:n          (induced_by_particle)
    process  SF2 = G          -> class:g          (via_process)
    residual SF3 = 13-AL-28   -> nuc:13_al_28     (produces_nuclide)
    quantity      = SIG       -> class:sig        (measures_quantity)

The quantity is empirically the 3rd comma-separated field AFTER the closing
paren of SF2 (verified across the corpus: "(74-W-182(N,EL),,STF)" -> STF,
"(26-FE-54(N,0),,EN)" -> EN, "(40-ZR-90(N,TOT),,SIG,,RAW)" -> SIG).

COMBINATION REACTIONS ARE SKIPPED, NOT GUESSED.  Ratios and sums are written
"((94-PU-239(N,F),,SIG)/(92-U-235(N,F),,SIG))" -- i.e. the content inside the
outer parens itself starts with "(".  Mis-parsing those would attribute one
nuclide's cross section to another, so they are counted and dropped.  Likewise
SUBENTs carrying several pointer-tagged REACTIONs ("REACTION  1(...)" /
"          2(...)") are dropped: their DATA columns are pointer-multiplexed and
attributing a value to the right reaction is not reliably decidable.

MEASUREMENT EVENTS ARE REIFIED  (the harvest conventions sec 4)
-----------------------------------------------------
A cross section is a function of incident energy, apparatus and technique.
Encoding that as has_sig_at_14mev / has_sig_at_15mev would mint a relation per
energy and destroy the shared vocabulary.  Energy is instead a property OF THE
MEASUREMENT EVENT:

    nuc:13_al_27  --has_measurement-->       meas:10001_002_e_1e5_1e6ev
    meas:...      --measures_quantity-->     class:sig
    meas:...      --at_energy_bin-->         bin:energy_100_1000_kev
    meas:...      --has_value_bin-->         bin:cross_section_0p01_0p1_b
    meas:...      --induced_by_particle-->   class:n
    meas:...      --via_process-->           class:g
    meas:...      --produces_nuclide-->      nuc:13_al_28
    meas:...      --used_facility-->         class:linac
    meas:...      --used_detector-->         class:scin
    meas:...      --used_method-->           class:tof
    meas:...      --measured_at_institute--> class:1usarpi

AGGREGATE LAYER ONLY  (the harvest conventions sec 6; the first-wave lesson)
------------------------------------------------------------------
A single SUBENT routinely tabulates hundreds of (energy, value) rows -- the
very first data SUBENT in the file has 608.  Emitting one event per row would
manufacture hundreds of near-duplicate triples inside one KG.  Instead, for
each (SUBENT, incident-energy band) we emit ONE event whose value is the MEDIAN
over the rows falling in that band.  A 608-row excitation function therefore
yields at most 8 events, and the shape of the excitation function survives as
the sequence of per-band medians.

BINNING: physically meaningful, not quantiles.
    energy   nuclear-data convention, 8 bands: cold <0.025 eV, thermal, epithermal,
             resonance/intermediate, fast, 1-20 MeV, intermediate, >1 GeV
    barns    decades, 1e-6 .. 1e4 b
    no-dim   decades
    eV-valued quantities (widths, resonance energies) decades in eV
    Z, A     nuclear shell / mass-region brackets
Value bins are emitted ONLY when the reported unit is one we can normalise with
confidence (barn family / NO-DIM / eV family); otherwise the event still gets
its energy and apparatus edges but no has_value_bin.  We never mix units inside
a bin.

year: parsed from the REFERENCE date field, e.g. (J,PR,178,1746,196902) -> 1969.
      Only ever a year actually read from the record; otherwise null.
doi : EXFOR REFERENCE codes are journal citations, not DOIs -> "" always.

Run:
    python -m data_pipeline.harvest_exfor
"""
from __future__ import annotations

import argparse
import math
import os
import re
from collections import defaultdict

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "exfor")
PROC = os.path.join(DATA_ROOT, "processed", "exfor")
MASTER = os.path.join(RAW, "exfor-2025.txt")

SOURCE_DOMAIN = "exfor"
TRIPLE_CAP = 2_000_000

# ---------------------------------------------------------------------------
# bin edges
# ---------------------------------------------------------------------------
# incident energy, eV.  Standard neutron-physics bands rather than raw decades.
_E_BANDS = [
    (0.0, 0.025, "energy_cold_lt_0p025_ev", "cold, <0.025 eV"),
    (0.025, 1.0, "energy_thermal_0p025_1_ev", "thermal, 0.025-1 eV"),
    (1.0, 1e3, "energy_epithermal_1_1000_ev", "epithermal, 1 eV-1 keV"),
    (1e3, 1e5, "energy_resonance_1_100_kev", "resonance/intermediate, 1-100 keV"),
    (1e5, 1e6, "energy_fast_0p1_1_mev", "fast, 0.1-1 MeV"),
    (1e6, 2e7, "energy_fast_1_20_mev", "fast, 1-20 MeV"),
    (2e7, 1e9, "energy_intermediate_20_1000_mev", "intermediate, 20 MeV-1 GeV"),
    (1e9, math.inf, "energy_high_gt_1_gev", "high energy, >1 GeV"),
]

_BARN_EDGES = [0.0, 1e-6, 1e-4, 1e-2, 1e-1, 1.0, 10.0, 1e2, 1e4, math.inf]
_NODIM_EDGES = [0.0, 1e-6, 1e-4, 1e-2, 1e-1, 1.0, 10.0, 1e2, math.inf]
_EV_EDGES = [0.0, 1e-2, 1.0, 1e2, 1e4, 1e6, 1e8, math.inf]

_A_EDGES = [0, 5, 20, 56, 100, 150, 210, 250, math.inf]
_Z_EDGES = [0, 10, 20, 40, 60, 80, 93, math.inf]

# unit -> (family, multiplier to the family's canonical unit)
_UNITS = {
    # cross-section family, canonical = barn
    "B": ("barn", 1.0), "MB": ("barn", 1e-3), "MICRO-B": ("barn", 1e-6),
    "MU-B": ("barn", 1e-6), "NO-B": ("barn", 1e-9), "NB": ("barn", 1e-9),
    "PB": ("barn", 1e-12), "KB": ("barn", 1e3),
    # dimensionless
    "NO-DIM": ("nodim", 1.0), "PER-CENT": ("nodim", 1e-2), "PRT/REACT": ("nodim", 1.0),
    # energy family, canonical = eV
    "EV": ("ev", 1.0), "KEV": ("ev", 1e3), "MEV": ("ev", 1e6), "GEV": ("ev", 1e9),
    "MILLI-EV": ("ev", 1e-3),
}
_FAMILY_BINS = {
    "barn": (_BARN_EDGES, "cross_section", "b", "b"),
    "nodim": (_NODIM_EDGES, "dimensionless_value", "", ""),
    "ev": (_EV_EDGES, "energy_value", "ev", "eV"),
}
# incident-energy headings we accept, in preference order
_EN_HEADINGS = ("EN", "EN-CM", "EN-MEAN", "EN-DUMMY")

# readable names for the commonest EXFOR quantity codes (SF5/SF6).  Anything not
# listed keeps its code as text -- we never invent a meaning we did not read.
_QUANT_TEXT = {
    "SIG": "cross section", "DA": "differential cross section (angle)",
    "DE": "differential cross section (energy)", "DA/DE": "double differential cross section",
    "TTY": "thick target yield", "RI": "resonance integral", "WID": "resonance width",
    "EN": "resonance energy", "D": "level spacing", "STF": "strength function",
    "NU": "neutron multiplicity", "AKE": "average kinetic energy", "POL": "polarization",
    "AP": "scattering radius", "MLT": "multiplicity", "FY": "fission yield",
    "SIG/RAT": "cross section ratio", "ARE": "resonance area", "AMP": "amplitude",
    "KER": "kerma", "ALF": "alpha (capture/fission ratio)", "J": "spin",
    "L": "orbital angular momentum", "TEM": "temperature", "DR": "damage rate",
}
_PARTICLE_TEXT = {
    "N": "neutron", "P": "proton", "D": "deuteron", "T": "triton", "A": "alpha",
    "G": "gamma", "HE3": "helion (He-3)", "E": "electron", "MU": "muon",
    "PIP": "pi+ meson", "PIN": "pi- meson", "PI0": "pi0 meson", "H": "proton",
    "HVY": "heavy ion", "0": "no incident particle",
}
_PROCESS_TEXT = {
    "G": "radiative capture", "EL": "elastic scattering", "INL": "inelastic scattering",
    "TOT": "total", "F": "fission", "ABS": "absorption", "NON": "nonelastic",
    "X": "inclusive production", "2N": "(n,2n)", "3N": "(n,3n)", "4N": "(n,4n)",
    "P": "proton emission", "A": "alpha emission", "D": "deuteron emission",
    "T": "triton emission", "N": "neutron emission", "SCT": "scattering",
    "0": "no reaction (resonance parameters)", "HE3": "He-3 emission",
    "NP": "(n,np)", "NA": "(n,na)", "2A": "two-alpha emission", "FUS": "fusion",
}

_NUC_RE = re.compile(r"^(\d{1,3})-([A-Z]{1,3})-(\d{1,3})(?:-([A-Z0-9+]{1,4}))?$")
# EXFOR institute code: area digit + 3-letter country + 3-char lab, e.g. 1USARPI
_INST_RE = re.compile(r"^\d[A-Z]{3}[A-Z0-9]{3}$")
_REF_YEAR_RE = re.compile(r",(\d{4})(?:\d{2})?\)?\s*$")


# ---------------------------------------------------------------------------
# primitives
# ---------------------------------------------------------------------------
def _num(s: str):
    """EXFOR 11-char numeric field -> float or None.

    Handles the shorthand exponent where the 'E' is omitted and the sign is
    padded with spaces:  "2.60 -04" == "2.60-04" == 2.60e-4.
    """
    s = s.strip()
    if not s:
        return None
    s = s.replace(" ", "")
    try:
        return float(s)
    except ValueError:
        pass
    m = re.match(r"^([+-]?(?:\d+\.?\d*|\.\d+))([+-]\d+)$", s)
    if m:
        try:
            return float(m.group(1) + "E" + m.group(2))
        except ValueError:
            return None
    return None


def _fields(line: str, n: int) -> list[str]:
    """Split a card image into n 11-char fields (6 per physical line)."""
    return [line[i * 11:(i + 1) * 11] for i in range(n)]


def _num_slug(x: float) -> str:
    if x == math.inf:
        return "inf"
    if float(x).is_integer() and abs(x) < 1e15:
        return str(int(x))
    return f"{x:g}".replace(".", "p").replace("-", "neg").replace("+", "")


def _num_txt(x: float) -> str:
    if x == math.inf:
        return "inf"
    return str(int(x)) if (float(x).is_integer() and abs(x) < 1e15) else f"{x:g}"


def _bin(prop: str, v: float, edges, unit_slug: str = "", unit_txt: str = ""):
    if v is None or not math.isfinite(v):
        return None
    av = abs(v)
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= av < hi:
            bid = f"bin:{prop}_{_num_slug(lo)}_{_num_slug(hi)}"
            if unit_slug:
                bid += f"_{unit_slug}"
            txt = f"{_num_txt(lo)}-{_num_txt(hi)}"
            if unit_txt:
                txt += f" {unit_txt}"
            return bid, txt
    return None


def _energy_band(ev: float):
    if ev is None or not math.isfinite(ev) or ev < 0:
        return None
    for lo, hi, slug, txt in _E_BANDS:
        if lo <= ev < hi:
            return f"bin:{slug}", txt
    return None


_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-+/*.]*$")


def _codes(lines: list[str]) -> list[str]:
    """Pull the coded values out of a BIB field, LINE BY LINE.

    EXFOR writes a coded BIB field as a leading (CODE) followed by free-text
    explanation, continuing on later lines that again LEAD with their code:

        DETECTOR   (SCIN) 1.25-m diameter liquid scintillator.
                   (NAICR) Flux monitored by B10(4)C-NaI crystals on
                    photomultiplier tube. Relative efficiency calculated

    Only a parenthesis group at the START of a line is a code.  Scanning the
    whole joined text instead would harvest "(4)" out of the prose "B10(4)C"
    and mint a bogus class:detector_4 -- which is exactly what it did before
    this was tightened.
    """
    out = []
    for raw in lines:
        s = raw.strip()
        if not s.startswith("("):
            continue
        grp = _balanced(s)
        if grp is None:
            continue
        for p in grp.split(","):
            p = p.strip()
            # a bare number is a quantity in prose, never a dictionary code
            if p and _CODE_RE.match(p) and len(p) <= 20 and not p.isdigit():
                out.append(p)
    seen, uniq = set(), []
    for c in out:
        if c not in seen:
            seen.add(c)
            uniq.append(c)
    return uniq


def _balanced(text: str):
    """Return the first balanced (...) group's INNER content, or None."""
    i = text.find("(")
    if i < 0:
        return None
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "(":
            depth += 1
        elif text[j] == ")":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
    return None


def _split_top(s: str, sep: str = ",") -> list[str]:
    """Split on `sep` at paren depth 0."""
    out, depth, cur = [], 0, []
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == sep and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return out


def parse_reaction(text: str):
    """'(13-AL-27(N,G)13-AL-28,,SIG,,RAW)' -> dict, or None if not parseable.

    Returns None for combination (ratio/sum) reactions and anything whose
    target is not a well-formed nuclide code.
    """
    inner = _balanced(text)
    if inner is None:
        return None
    inner = inner.strip()
    if inner.startswith("("):          # ((A)/(B)) ratio or sum -> refuse
        return None
    k = inner.find("(")
    if k < 0:
        return None
    target = inner[:k].strip()
    tm = _NUC_RE.match(target)
    if not tm:
        return None
    sf2 = _balanced(inner[k:])
    if sf2 is None:
        return None
    rest = inner[k:]
    depth = 0
    end = None
    for j, ch in enumerate(rest):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                end = j
                break
    if end is None:
        return None
    tail = rest[end + 1:]
    parts = _split_top(tail)
    residual = parts[0].strip() if parts else ""
    quantity = parts[2].strip().upper() if len(parts) > 2 else ""
    if not quantity:
        return None
    sf2parts = _split_top(sf2)
    incident = sf2parts[0].strip().upper() if sf2parts else ""
    process = sf2parts[1].strip().upper() if len(sf2parts) > 1 else ""
    if not incident or not process:
        return None
    rm = _NUC_RE.match(residual) if residual else None
    return dict(target=target, target_m=tm, incident=incident, process=process,
                residual=(residual if rm else ""), residual_m=rm, quantity=quantity)


# ---------------------------------------------------------------------------
# streaming reader
# ---------------------------------------------------------------------------
def iter_subents(path: str, limit_lines: int | None = None):
    """Yield (entry, subnum, bib, common, data) for every SUBENT.

    bib    : {keyword: [(pointer, content_line), ...]}
    common : {heading: (unit, value)}
    data   : (headings, units, rows)  with rows a list of list[float|None]
    """
    entry = None
    with open(path, "r", errors="replace") as fh:
        state = None
        bib = None
        subnum = None
        common_raw = data_raw = None
        ncol = 0
        for ln, line in enumerate(fh):
            if limit_lines is not None and ln >= limit_lines:
                break
            line = line.rstrip("\n")
            kw = line[:11].rstrip()
            if kw == "ENTRY":
                entry = line[11:22].strip()
                continue
            if kw == "SUBENT":
                acc = line[11:22].strip()
                entry = acc[:5]
                subnum = acc[5:8]
                bib, common_raw, data_raw, state = {}, None, None, None
                continue
            if kw == "ENDSUBENT":
                if subnum is not None:
                    yield entry, subnum, bib or {}, common_raw, data_raw
                subnum, bib, common_raw, data_raw, state = None, None, None, None, None
                continue
            if subnum is None:
                continue
            if kw == "BIB":
                state = "bib"
                continue
            if kw == "ENDBIB":
                state = None
                continue
            if kw in ("COMMON", "DATA"):
                try:
                    ncol = int(line[11:22])
                except ValueError:
                    ncol = 0
                state = "common_head" if kw == "COMMON" else "data_head"
                buf = []
                if kw == "COMMON":
                    common_raw = {"ncol": ncol, "lines": buf}
                else:
                    data_raw = {"ncol": ncol, "lines": buf}
                continue
            if kw in ("ENDCOMMON", "ENDDATA"):
                state = None
                continue
            if kw in ("NOCOMMON", "ENDENTRY", "MASTER", "NODATA"):
                continue
            if state == "bib":
                cur_kw = line[:10].strip()
                ptr = line[10:11]
                content = line[11:66]
                if cur_kw:
                    bib.setdefault(cur_kw, []).append([ptr, content])
                elif bib:
                    # continuation of the most recently opened keyword
                    last = next(reversed(bib))
                    bib[last].append([ptr, content])
            elif state in ("common_head", "data_head"):
                (common_raw if state == "common_head" else data_raw)["lines"].append(line)


def _parse_table(raw: dict):
    """{'ncol':n,'lines':[...]} -> (headings, pointers, units, rows)."""
    if not raw or raw["ncol"] <= 0 or not raw["lines"]:
        return [], [], [], []
    ncol = raw["ncol"]
    per = 6
    nlines = (ncol + per - 1) // per
    lines = raw["lines"]
    if len(lines) < 2 * nlines:
        return [], [], [], []
    head_lines, unit_lines = lines[:nlines], lines[nlines:2 * nlines]
    heads, ptrs, units = [], [], []
    for i in range(nlines):
        take = min(per, ncol - i * per)
        for f in _fields(head_lines[i], take):
            heads.append(f[:10].strip())
            ptrs.append(f[10:11].strip())
        for f in _fields(unit_lines[i], take):
            units.append(f[:10].strip())
    rows = []
    body = lines[2 * nlines:]
    for i in range(0, len(body) - nlines + 1, nlines):
        vals = []
        for j in range(nlines):
            take = min(per, ncol - j * per)
            vals.extend(_num(f) for f in _fields(body[i + j], take))
        rows.append(vals)
    return heads, ptrs, units, rows


def _bib_text(bib: dict, key: str) -> str:
    return " ".join(c for _, c in bib.get(key, [])).strip()


def _bib_lines(bib: dict, key: str) -> list[str]:
    """Content lines of a BIB keyword, kept SEPARATE (see _codes)."""
    return [c for _, c in bib.get(key, [])]


def _bib_year(bib: dict):
    for _, content in bib.get("REFERENCE", []):
        m = _REF_YEAR_RE.search(content.strip())
        if m:
            y = int(m.group(1))
            if 1900 <= y <= 2026:
                return y
        for mm in re.finditer(r"(\d{4})(?:\d{2})?\)", content):
            y = int(mm.group(1))
            if 1900 <= y <= 2026:
                return y
    return None


# ---------------------------------------------------------------------------
# harvest
# ---------------------------------------------------------------------------
def harvest_exfor(limit_lines=None, stride=1, recon=False):
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(MASTER):
        raise FileNotFoundError(
            f"{MASTER} missing. Download once with:\n"
            '  curl -sL "https://nds.iaea.org/nrdc/exfor-master/exfor-2025/exfor-2025.zip"'
            f" -o {RAW}/exfor-2025.zip && unzip -o {RAW}/exfor-2025.zip -d {RAW}")

    stats = defaultdict(int)
    events = []          # (entry, subnum, payload) collected before subsampling
    header_bib: dict = {}
    cur_entry = None

    for entry, subnum, bib, common_raw, data_raw in iter_subents(MASTER, limit_lines):
        if entry != cur_entry:
            cur_entry, header_bib = entry, {}
        if subnum == "001":
            header_bib = bib
            stats["entries"] += 1
            continue
        stats["subents"] += 1

        rl = bib.get("REACTION")
        if not rl:
            stats["no_reaction"] += 1
            continue
        # group REACTION content by pointer; >1 group == pointer-multiplexed
        groups = defaultdict(list)
        for ptr, content in rl:
            groups[ptr.strip()].append(content)
        if len(groups) > 1:
            stats["skip_multi_pointer"] += 1
            continue
        rtext = " ".join(next(iter(groups.values())))
        rc = parse_reaction(rtext)
        if rc is None:
            inner = _balanced(rtext)
            if inner is not None and inner.strip().startswith("("):
                stats["skip_combination"] += 1
            else:
                stats["skip_unparseable"] += 1
            continue

        heads, ptrs, units, rows = _parse_table(data_raw)
        if not rows:
            stats["no_data"] += 1
            continue
        chead, cptr, cunit, crows = _parse_table(common_raw)

        # ---- incident energy: prefer a DATA column, else a COMMON scalar ----
        e_idx = e_unit = None
        for want in _EN_HEADINGS:
            if want in heads:
                e_idx = heads.index(want)
                e_unit = units[e_idx]
                break
        e_const = None
        if e_idx is None and crows:
            for want in _EN_HEADINGS:
                if want in chead:
                    i = chead.index(want)
                    e_const = (crows[0][i], cunit[i])
                    break
            if e_const is None and "EN-MIN" in chead and "EN-MAX" in chead:
                lo = crows[0][chead.index("EN-MIN")]
                hi = crows[0][chead.index("EN-MAX")]
                if lo is not None and hi is not None and lo > 0 and hi > 0:
                    e_const = (math.sqrt(lo * hi), cunit[chead.index("EN-MIN")])
        if e_idx is None and e_const is None:
            stats["no_energy"] += 1
            continue

        # ---- value column ----
        v_idx = None
        for i, h in enumerate(heads):
            if h == "DATA" and (not ptrs[i] or ptrs[i] == next(iter(groups))):
                v_idx = i
                break
        if v_idx is None:
            stats["no_value"] += 1
            continue
        v_unit = units[v_idx]

        def to_ev(val, unit):
            fam = _UNITS.get(unit.upper())
            if val is None or fam is None or fam[0] != "ev":
                return None
            return val * fam[1]

        # ---- group rows into energy bands, median value per band ----
        by_band = defaultdict(list)
        for r in rows:
            if e_idx is not None:
                ev = to_ev(r[e_idx] if e_idx < len(r) else None, e_unit)
            else:
                ev = to_ev(e_const[0], e_const[1])
            band = _energy_band(ev) if ev is not None else None
            if band is None:
                continue
            val = r[v_idx] if v_idx < len(r) else None
            by_band[band].append(val)
        if not by_band:
            stats["no_binnable_energy"] += 1
            continue

        fac_raw = _codes(_bib_lines(bib, "FACILITY") or _bib_lines(header_bib, "FACILITY"))
        det = _codes(_bib_lines(bib, "DETECTOR") or _bib_lines(header_bib, "DETECTOR"))
        met = _codes(_bib_lines(bib, "METHOD") or _bib_lines(header_bib, "METHOD"))
        inst = _codes(_bib_lines(bib, "INSTITUTE") or _bib_lines(header_bib, "INSTITUTE"))
        # FACILITY is coded "(<apparatus>,<institute>)", e.g. "(LINAC,1USARPI)".
        # Route the institute half to the institute namespace so a laboratory is
        # one entity, not one "facility" node plus one "institute" node.
        fac = [c for c in fac_raw if not _INST_RE.match(c)]
        for c in fac_raw:
            if _INST_RE.match(c) and c not in inst:
                inst.append(c)
        year = _bib_year(bib) or _bib_year(header_bib)

        for band, vals in by_band.items():
            good = [v for v in vals if v is not None and math.isfinite(v)]
            median = float(np.median(good)) if good else None
            events.append((entry, subnum, band, rc, median, v_unit,
                           fac[:3], det[:3], met[:3], inst[:2], year))
        stats["usable_subents"] += 1
        stats["events"] += len(by_band)

    print(f"[exfor] scan: {dict(stats)}")
    if recon:
        return stats, events

    # ---- deterministic subsampling to the ~2M cap ---------------------------
    # ~10 triples per event; keep a uniform stride over events sorted by
    # (entry, subnum, band) so the sample spans the whole accession range
    # rather than the head of the file.
    events.sort(key=lambda e: (e[0], e[1], e[2][0]))
    est_per_event = 10
    n_keep = max(1, TRIPLE_CAP // est_per_event)
    if len(events) > n_keep:
        stride = max(2, math.ceil(len(events) / n_keep))
        events = events[::stride]
        print(f"[exfor] subsampled with uniform stride {stride} "
              f"over events sorted by (entry, subnum, energy band) -> {len(events)} events")

    # ---- emit ---------------------------------------------------------------
    rows_out: list[tuple] = []
    ent: dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}
    # id injectivity ledger: source key -> entity id
    ledger: dict[str, str] = {}

    def reg(key: str, eid: str, text: str, etype: str):
        prev = ledger.get(key)
        if prev is None:
            ledger[key] = eid
        elif prev != eid:
            raise AssertionError(f"id instability: {key!r} -> {prev!r} and {eid!r}")
        ent.setdefault(eid, (text, etype))
        return eid

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov, year):
        ent.setdefault(h_id, (h_txt, h_ty))
        ent.setdefault(t_id, (t_txt, t_ty))
        rels.setdefault(rid, rtxt)
        rows_out.append((h_id, rid, t_id, h_txt, rtxt, t_txt, h_ty, t_ty,
                         SOURCE_DOMAIN, prov, year, ""))

    def nuc_id(code: str, m):
        z, sym, a = m.group(1), m.group(2), m.group(3)
        iso = m.group(4)
        eid = f"nuc:{int(z)}_{sym.lower()}_{int(a)}" + (f"_{iso.lower()}" if iso else "")
        txt = f"{sym.title()}-{int(a)}" if int(a) else f"{sym.title()} (natural)"
        if iso:
            txt += f" ({iso})"
        return reg(f"nuc|{code}", eid, txt, "Nuclide"), txt, (int(z), sym, int(a))

    def cls_id(kind: str, code: str, text: str):
        # NAMESPACE THE CLASS IDS BY ROLE.  EXFOR draws these codes from several
        # independent dictionaries that genuinely overlap:
        #   * FACILITY is written "(LINAC,1USARPI)" -- apparatus type AND the
        #     institute code, so institute codes leak into the facility field;
        #   * the incident-particle and exit-channel slots of SF2 share an
        #     alphabet ("N" = neutron and neutron-emission, "G" = gamma and
        #     radiative capture, likewise P/D/T/A).
        # A bare class:<code> silently merged those into one node -- exactly the
        # kind of quiet id collapse that cost the first wave 239 species.  The
        # injectivity assertion below caught it; this prefix is the fix.
        eid = f"class:{kind}_{code.lower()}"
        return reg(f"class|{kind}|{code}", eid, text, "Class"), text

    nuc_done: set[str] = set()

    def ground(nid, ntxt, z, sym, a, prov, year):
        """Emit the unconditional element / Z / A facts for a nuclide, once."""
        if nid in nuc_done:
            return
        nuc_done.add(nid)
        e_id = reg(f"elem|{sym}", f"elem:{sym.lower()}", sym.title(), "Element")
        emit(nid, ntxt, "Nuclide", "has_element", "has element",
             e_id, sym.title(), "Element", prov, year)
        zb = _bin("atomic_number", z, _Z_EDGES)
        if zb:
            emit(nid, ntxt, "Nuclide", "has_atomic_number_bin",
                 "has atomic number bin", zb[0], zb[1], "Bin", prov, year)
        if a:
            ab = _bin("mass_number", a, _A_EDGES)
            if ab:
                emit(nid, ntxt, "Nuclide", "has_mass_number_bin",
                     "has mass number bin", ab[0], ab[1], "Bin", prov, year)

    for (entry, subnum, band, rc, median, v_unit, fac, det, met, inst, year) in events:
        prov = f"exfor#{entry}.{subnum}"
        t_id, t_txt, (z, sym, a) = nuc_id(rc["target"], rc["target_m"])
        band_id, band_txt = band
        ev_id = f"meas:{entry}_{subnum}_{band_id.split(':', 1)[1]}"
        ev_txt = (f"{_QUANT_TEXT.get(rc['quantity'], rc['quantity'])} of {t_txt} "
                  f"({rc['incident']},{rc['process']}), {band_txt}")

        emit(t_id, t_txt, "Nuclide", "has_measurement", "has measurement",
             ev_id, ev_txt, "Measurement", prov, year)

        q_id, q_txt = cls_id("quantity", rc["quantity"],
                             _QUANT_TEXT.get(rc["quantity"], rc["quantity"]))
        emit(ev_id, ev_txt, "Measurement", "measures_quantity", "measures quantity",
             q_id, q_txt, "Class", prov, year)
        emit(ev_id, ev_txt, "Measurement", "at_energy_bin", "at energy bin",
             band_id, band_txt, "Bin", prov, year)

        p_id, p_txt = cls_id("particle", rc["incident"],
                             _PARTICLE_TEXT.get(rc["incident"], rc["incident"]))
        emit(ev_id, ev_txt, "Measurement", "induced_by_particle", "induced by particle",
             p_id, p_txt, "Class", prov, year)
        pr_id, pr_txt = cls_id("process", rc["process"],
                               _PROCESS_TEXT.get(rc["process"], rc["process"]))
        emit(ev_id, ev_txt, "Measurement", "via_process", "via process",
             pr_id, pr_txt, "Class", prov, year)

        if rc["residual"]:
            r_id, r_txt, _ = nuc_id(rc["residual"], rc["residual_m"])
            if r_id != t_id:
                emit(ev_id, ev_txt, "Measurement", "produces_nuclide", "produces nuclide",
                     r_id, r_txt, "Nuclide", prov, year)

        fam = _UNITS.get(v_unit.upper())
        if median is not None and fam is not None and fam[0] in _FAMILY_BINS:
            edges, prop, uslug, utxt = _FAMILY_BINS[fam[0]]
            vb = _bin(prop, median * fam[1], edges, uslug, utxt)
            if vb:
                emit(ev_id, ev_txt, "Measurement", "has_value_bin", "has value bin",
                     vb[0], vb[1], "Bin", prov, year)

        for code in fac:
            cid, ctxt = cls_id("facility", code, code)
            emit(ev_id, ev_txt, "Measurement", "used_facility", "used facility",
                 cid, ctxt, "Class", prov, year)
        for code in det:
            cid, ctxt = cls_id("detector", code, code)
            emit(ev_id, ev_txt, "Measurement", "used_detector", "used detector",
                 cid, ctxt, "Class", prov, year)
        for code in met:
            cid, ctxt = cls_id("method", code, code)
            emit(ev_id, ev_txt, "Measurement", "used_method", "used method",
                 cid, ctxt, "Class", prov, year)
        for code in inst:
            cid, ctxt = cls_id("institute", code, code)
            emit(ev_id, ev_txt, "Measurement", "measured_at_institute",
                 "measured at institute", cid, ctxt, "Class", prov, year)

        # ---- unconditional nuclide facts ----
        # Ground EVERY nuclide we mint, target and residual alike.  Grounding
        # only targets left 1,666 residual nuclides as bare nodes hanging off a
        # single produces_nuclide edge, with no element or mass-region context.
        ground(t_id, t_txt, z, sym, a, prov, year)
        if rc["residual"] and rc["residual_m"] is not None:
            r_id2, r_txt2, (rz, rsym, ra) = nuc_id(rc["residual"], rc["residual_m"])
            ground(r_id2, r_txt2, rz, rsym, ra, prov, year)

    # ---- ID INJECTIVITY ASSERTION (first-wave lesson) ----------------------
    keys, ids = list(ledger.keys()), list(ledger.values())
    if len(set(ids)) != len(set(keys)):
        collide = defaultdict(list)
        for k, v in ledger.items():
            collide[v].append(k)
        bad = {v: ks for v, ks in collide.items() if len(ks) > 1}
        raise AssertionError(
            f"id map is NOT injective: {len(set(keys))} source keys -> "
            f"{len(set(ids))} ids. examples: {list(bad.items())[:5]}")
    print(f"[exfor] id injectivity OK: {len(keys)} source keys -> {len(set(ids))} ids")

    df = pd.DataFrame(rows_out, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain",
        "provenance", "year", "doi"])
    df = df.drop_duplicates()
    df["year"] = df["year"].astype("Int64")
    assert len(df) > 0, "no triples built"
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)

    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()),
                 columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[exfor] triples={len(df):,} entities={len(ent):,} relations={len(rels)}")
    print(df["relation_id"].value_counts().to_string())
    return stats, events


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit-lines", type=int, default=None)
    ap.add_argument("--recon", action="store_true")
    a = ap.parse_args()
    harvest_exfor(limit_lines=a.limit_lines, recon=a.recon)
