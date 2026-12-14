"""Phase 0 harvest — Raman Open Database KG (id="raman_od").

Source
------
Raman Open Database (ROD), the Raman sibling of the Crystallography Open Database.
    landing:  https://solsa.crystallography.net/rod/
    id list:  https://solsa.crystallography.net/rod/result.php?format=lst   (1,133 ids)
    entries:  https://solsa.crystallography.net/rod/{ID}.rod                (CIF 2.0)

License (READ from the header of every downloaded .rod file, not assumed):
    "# This file is available in the Raman Open Database (ROD),
     # http://solsa.crystallography.net/rod/
     #
     # All data on this site have been placed in the public domain by the
     # contributors."
Public domain / CC0-equivalent, so redistribution of derived data is permitted.

Each .rod is a CIF carrying, in one block: the chemical identity of the sample
(formula, mineral name, systematic name), its crystallography (space group,
crystal system, cell), the full instrumental context of the Raman measurement
(laser wavelength and type, spectrometer make/model, grating, temperature,
pressure, integration time, environment), the bibliographic reference, and the
RAW SPECTRUM as a two-column `_raman_spectrum.raman_shift / .intensity` loop.

LINEAGE TO THE EXISTING `cod` KG  (recorded, as required)
---------------------------------------------------------
ROD entries cross-reference the Crystallography Open Database in two ways:
    _cod_database_code                      (797 / 1133 entries)
    _rod_related_entry.{database,code}      (database == "COD", 1108 entries)
We emit that link explicitly as
    samp:rod_<rodid> --has_cod_structure_entry--> cryst:<cod_id>
`cryst:<cod_id>` is EXACTLY the node id the existing `cod` KG uses for its
crystals, so those entities align across the two KGs by construction, while the
relations stay orthogonal: `cod` asserts diffraction-derived structure, `raman_od`
asserts vibrational spectroscopy.  For the same reason the shared attribute
namespaces are deliberately reused from `cod` (`element:`, `sg:`, `system:`,
`journal:`) rather than minted fresh, so an element or space group is one node
across both KGs.  Its own sample nodes use a fresh `samp:` prefix because a ROD
entry is a measured specimen, not a solved crystal structure.

KG model — MEASUREMENT EVENTS ARE REIFIED
----------------------------------------
A Raman band position depends on the excitation laser, the temperature and the
pressure; folding those into relation ids (`has_band_at_532nm`) would explode the
vocabulary.  Each ROD entry becomes one measurement event holding its conditions:

    samp:rod_1000001 --has_measurement-->               meas:rod_1000001
    meas:rod_1000001 --measures_property-->             class:raman_spectrum
    meas:rod_1000001 --at_excitation_wavelength_bin-->  bin:excitation_wavelength_510_540_nm
    meas:rod_1000001 --at_temperature_bin-->            bin:temperature_290_320_k
    meas:rod_1000001 --at_pressure_bin-->               bin:pressure_50_150_kpa
    meas:rod_1000001 --used_instrument-->               class:horiba_jobin_yvon_t64000
    meas:rod_1000001 --has_raman_band-->                bin:raman_shift_200_300_cm_1

SPECTRUM -> BANDS (this is the continuous-value binning for this KG)
--------------------------------------------------------------------
Storing raw (shift, intensity) pairs would be a signal dump, not a KG, and would
be a pure time-series-like payload of the kind the harvest conventions 6 tells us not to
triple-ify.  Instead each spectrum is reduced to its PEAK POSITIONS —
the physically meaningful discrete observable — with scipy.signal.find_peaks
using a prominence threshold set from the spectrum's own noise level, keeping at
most the 15 most prominent peaks per spectrum.  Peak positions are then binned
into standard vibrational-spectroscopy regions (lattice/external modes, metal-
oxygen stretches, fingerprint, ..., C-H / O-H stretch).  Intensities are discarded:
they are not calibrated across instruments in this database.

Binning: physically meaningful edges throughout (see _BAND_EDGES etc.), not
quantiles.

year: `_journal_year`.  doi: `_journal_paper_doi`.  Both taken as given, never fabricated.

Run:
    python -m data_pipeline.harvest_raman_od

Raw download (55 MB, 1133 files), done once:
    curl -s "https://solsa.crystallography.net/rod/result.php?format=lst" -o data/raw/raman_od/rod_ids.lst
    cat data/raw/raman_od/rod_ids.lst | xargs -P 16 -I{} \
        curl -s "https://solsa.crystallography.net/rod/{}.rod" -o data/raw/raman_od/cif/{}.rod
"""
from __future__ import annotations

import math
import os
import re

import numpy as np
import pandas as pd
from scipy.signal import find_peaks

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "raman_od")
PROC = os.path.join(DATA_ROOT, "processed", "raman_od")
_CIF_DIR = os.path.join(RAW, "cif")

SOURCE_DOMAIN = "raman_od"
MAX_PEAKS = 15

# ---- vibrational regions (cm-1), standard Raman assignment bands -----------
_BAND_EDGES = [0, 100, 200, 300, 400, 500, 700, 900, 1100, 1400, 1800, 2800, 3800, math.inf]

# excitation lasers actually present: 488, 514, 532, 633, 780, 785 nm
_EXC_EDGES = [0, 500, 540, 600, 700, 800, math.inf]
_TEMP_EDGES = [0, 100, 200, 290, 320, 500, 800, math.inf]         # K
_PRES_EDGES = [0, 50, 150, 1000, 10_000, 100_000, math.inf]        # kPa


def _num_slug(x: float) -> str:
    if x == math.inf:
        return "inf"
    return str(int(x)) if float(x).is_integer() else str(x).replace(".", "p")


def _num_txt(x: float) -> str:
    return "inf" if x == math.inf else (str(int(x)) if float(x).is_integer() else str(x))


def _bin(prop: str, v: float, edges: list[float], unit: str, unit_txt: str):
    if v is None or math.isnan(v):
        return None
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= v < hi:
            return (f"bin:{prop}_{_num_slug(lo)}_{_num_slug(hi)}_{unit}",
                    f"{_num_txt(lo)}-{_num_txt(hi)} {unit_txt}")
    return None


def _slug(text: str, maxlen: int = 80) -> str:
    """Identical to harvest_cod._slug, so `sg:`/`journal:`/`system:` ids align."""
    s = text.strip().lower()
    s = s.replace("-", " bar ")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return re.sub(r"-+", "-", s).strip("-")[:maxlen]


def _plain_slug(text: str, maxlen: int = 80) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.strip().lower())
    return re.sub(r"_+", "_", s).strip("_")[:maxlen]


# ---------------------------------------------------------------------------
# Minimal CIF reading (these files are machine-generated and very regular)
# ---------------------------------------------------------------------------
_TAG_RE = re.compile(r"^(_[A-Za-z0-9_.\[\]-]+)\s*(.*)$")


def _unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        v = v[1:-1]
    return v.strip()


def _read_cif(path: str) -> tuple[dict[str, str], list[float]]:
    """Return (scalar tag -> value, list of raman shift peak positions).

    Also handles the semicolon-delimited multi-line text fields and the
    `_raman_spectrum` two-column loop.
    """
    tags: dict[str, str] = {}
    shifts: list[float] = []
    intens: list[float] = []

    with open(path, "r", errors="replace") as fh:
        lines = [ln.rstrip("\n") for ln in fh]

    i, n = 0, len(lines)
    while i < n:
        ln = lines[i]
        s = ln.strip()
        if not s or s.startswith("#"):
            i += 1
            continue

        if s == "loop_":
            # collect the loop header tags
            i += 1
            hdr: list[str] = []
            while i < n and lines[i].strip().startswith("_"):
                hdr.append(lines[i].strip())
                i += 1
            is_spectrum = any(h.startswith("_raman_spectrum.") for h in hdr)
            # loop body
            while i < n:
                b = lines[i].strip()
                if not b or b == "loop_" or b.startswith("_") or b.startswith("data_"):
                    break
                if b.startswith(";"):
                    i += 1
                    while i < n and not lines[i].strip().startswith(";"):
                        i += 1
                    i += 1
                    continue
                if is_spectrum:
                    parts = b.split()
                    if len(parts) >= 2:
                        try:
                            shifts.append(float(parts[0]))
                            intens.append(float(parts[1]))
                        except ValueError:
                            pass
                else:
                    # remember simple 2+ column loops we care about (related entries)
                    tags.setdefault("__loop__" + "|".join(hdr), "")
                    key = "__looprow__" + "|".join(hdr)
                    tags[key] = tags.get(key, "") + b + "\n"
                i += 1
            continue

        m = _TAG_RE.match(s)
        if m and s.startswith("_"):
            tag, val = m.group(1), m.group(2)
            if val.strip() == "":
                # value may be on following line(s), possibly ;-delimited
                j = i + 1
                if j < n and lines[j].strip().startswith(";"):
                    buf = [lines[j].strip()[1:]]
                    j += 1
                    while j < n and not lines[j].strip().startswith(";"):
                        buf.append(lines[j])
                        j += 1
                    tags[tag] = " ".join(x.strip() for x in buf).strip()
                    i = j + 1
                    continue
                if j < n and not lines[j].strip().startswith("_") and lines[j].strip():
                    tags[tag] = _unquote(lines[j])
                    i = j + 1
                    continue
                tags[tag] = ""
                i += 1
                continue
            tags[tag] = _unquote(val)
            i += 1
            continue
        i += 1

    peaks = _pick_peaks(np.asarray(shifts, float), np.asarray(intens, float))
    return tags, peaks


def _pick_peaks(x: np.ndarray, y: np.ndarray) -> list[float]:
    """Peak positions of a Raman spectrum, most-prominent first (max MAX_PEAKS).

    Prominence threshold is derived from the spectrum's own robust noise scale
    (median absolute deviation of the first difference), so it adapts to the
    wildly different intensity scales across instruments in this database.
    """
    if x.size < 20 or y.size != x.size:
        return []
    order = np.argsort(x)
    x, y = x[order], y[order]
    if not np.all(np.isfinite(y)):
        keep = np.isfinite(y) & np.isfinite(x)
        x, y = x[keep], y[keep]
        if x.size < 20:
            return []
    d = np.diff(y)
    mad = float(np.median(np.abs(d - np.median(d)))) if d.size else 0.0
    noise = mad * 1.4826
    span = float(np.max(y) - np.min(y))
    if span <= 0:
        return []
    prom = max(noise * 5.0, span * 0.02)
    idx, props = find_peaks(y, prominence=prom)
    if idx.size == 0:
        return []
    order = np.argsort(props["prominences"])[::-1][:MAX_PEAKS]
    return [float(x[idx[k]]) for k in sorted(order)]


_ELEM_RE = re.compile(r"([A-Z][a-z]?)")


def _elements(formula: str) -> list[str]:
    """Element symbols from a CIF `_chemical_formula_sum` like 'Fe2 O3'."""
    out: list[str] = []
    for tok in formula.split():
        m = _ELEM_RE.match(tok)
        if m:
            sym = m.group(1)
            if sym not in out:
                out.append(sym)
    return out


# International Tables space-group number -> crystal system. Only 28 of the 1133
# entries carry the explicit `_space_group_crystal_system` tag, but 1086 carry
# `_space_group_IT_number`, and the number -> system map is exact and standard.
_IT_SYSTEM = [(2, "triclinic"), (15, "monoclinic"), (74, "orthorhombic"),
              (142, "tetragonal"), (167, "trigonal"), (194, "hexagonal"),
              (230, "cubic")]


def _system_from_it(it: str) -> str:
    m = re.match(r"^\s*(\d+)", str(it))
    if not m:
        return ""
    n = int(m.group(1))
    if not 1 <= n <= 230:
        return ""
    for hi, name in _IT_SYSTEM:
        if n <= hi:
            return name
    return ""


def _f(v: str) -> float | None:
    if not v:
        return None
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", str(v))
    if not m:
        return None
    try:
        x = float(m.group(1))
    except ValueError:
        return None
    return None if math.isnan(x) else x


def _cod_codes(tags: dict[str, str]) -> list[str]:
    """COD ids referenced by this ROD entry (direct tag + related-entry loop)."""
    out: list[str] = []
    direct = tags.get("_cod_database_code", "").strip()
    if re.fullmatch(r"\d{7}", direct):
        out.append(direct)
    for key, body in tags.items():
        if not key.startswith("__looprow__") or "_rod_related_entry." not in key:
            continue
        hdr = key[len("__looprow__"):].split("|")
        try:
            i_code = hdr.index("_rod_related_entry.code")
            i_db = hdr.index("_rod_related_entry.database")
        except ValueError:
            continue
        for row in body.splitlines():
            parts = row.split()
            if len(parts) > max(i_code, i_db):
                if parts[i_db].upper() == "COD" and re.fullmatch(r"\d{7}", parts[i_code]):
                    if parts[i_code] not in out:
                        out.append(parts[i_code])
    return out


def harvest_raman_od() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.isdir(_CIF_DIR) or not os.listdir(_CIF_DIR):
        raise FileNotFoundError(
            f"Raw ROD CIFs missing at {_CIF_DIR}. See the download commands in this "
            f"module's docstring.")

    rows: list[dict] = []
    ent: dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov, year, doi):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=h_txt, relation_text=rtxt, tail_text=t_txt,
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov, year=year, doi=doi))

    files = sorted(f for f in os.listdir(_CIF_DIR) if f.endswith(".rod"))
    n_ok = n_cod = n_peaks = 0

    for fn in files:
        rod_id = fn[:-4]
        tags, peaks = _read_cif(os.path.join(_CIF_DIR, fn))
        formula = tags.get("_chemical_formula_sum", "").strip()
        if not formula:
            continue
        n_ok += 1

        s_id = f"samp:rod_{rod_id}"
        s_txt = f"{formula} (ROD {rod_id})"
        prov = f"raman_od#{rod_id}"
        year = tags.get("_journal_year", "").strip()
        year = year if re.fullmatch(r"\d{4}", year) else ""
        doi = tags.get("_journal_paper_doi", "").strip()
        if doi.lower() in ("?", ".", "na", "none"):
            doi = ""

        def E(rid, rtxt, t_id, t_txt, t_ty, head=None, h_txt=None, h_ty="Sample"):
            emit(head or s_id, h_txt or s_txt, h_ty, rid, rtxt,
                 t_id, t_txt, t_ty, prov, year, doi)

        # ---- sample identity / crystallography (unconditional facts) --------
        E("has_chemical_formula", "has chemical formula",
          f"formula:{_plain_slug(formula)}", formula, "Formula")
        for sym in _elements(formula):
            E("contains_element", "contains element",
              f"element:{sym.lower()}", sym, "Element")

        mineral = tags.get("_chemical_name_mineral", "").strip()
        if mineral and mineral not in ("?", "."):
            E("has_mineral_name", "has mineral name",
              f"class:{_plain_slug(mineral)}", mineral, "Class")

        system = tags.get("_space_group_crystal_system", "").strip().lower()
        if not system or system in ("?", "."):
            system = _system_from_it(tags.get("_space_group_IT_number", ""))
        if system and system not in ("?", "."):
            E("has_crystal_system", "has crystal system",
              f"system:{system}", system, "CrystalSystem")

        sg = (tags.get("_symmetry_space_group_name_H-M")
              or tags.get("_space_group_name_H-M_alt") or "").strip()
        if sg and sg not in ("?", "."):
            E("has_space_group", "has space group", f"sg:{_slug(sg)}", sg, "SpaceGroup")

        journal = tags.get("_journal_name_full", "").strip()
        if journal and journal not in ("?", "."):
            E("published_in", "published in",
              f"journal:{_slug(journal)}", journal, "Journal")

        source = tags.get("_chemical_compound_source", "").strip()
        if source and source not in ("?", "."):
            E("has_compound_source", "has compound source",
              f"class:{_plain_slug(source)}", source, "Class")

        # ---- LINEAGE: link to the existing `cod` KG's crystal nodes ---------
        for code in _cod_codes(tags):
            n_cod += 1
            E("has_cod_structure_entry", "has cod structure entry",
              f"cryst:{code}", f"COD entry {code}", "Crystal")

        # ---- the Raman measurement event, with its conditions ---------------
        m_id = f"meas:rod_{rod_id}"
        m_txt = f"Raman measurement of {formula} (ROD {rod_id})"
        E("has_measurement", "has measurement", m_id, m_txt, "Measurement")

        def M(rid, rtxt, t_id, t_txt, t_ty):
            emit(m_id, m_txt, "Measurement", rid, rtxt, t_id, t_txt, t_ty,
                 prov, year, doi)

        M("measures_property", "measures property",
          "class:raman_spectrum", "Raman spectrum", "Class")

        exc = _f(tags.get("_raman_measurement_device.excitation_laser_wavelength", ""))
        b = _bin("excitation_wavelength", exc, _EXC_EDGES, "nm", "nm") if exc else None
        if b:
            M("at_excitation_wavelength_bin", "at excitation wavelength bin",
              b[0], b[1], "Bin")

        laser = tags.get("_raman_measurement_device.excitation_laser_type", "").strip()
        if laser and laser not in ("?", "."):
            M("used_laser_type", "used laser type",
              f"class:{_plain_slug(laser)}", laser, "Class")

        temp = _f(tags.get("_raman_measurement.temperature", ""))
        b = _bin("temperature", temp, _TEMP_EDGES, "k", "K") if temp else None
        if b:
            M("at_temperature_bin", "at temperature bin", b[0], b[1], "Bin")

        pres = _f(tags.get("_raman_measurement.pressure", ""))
        b = _bin("pressure", pres, _PRES_EDGES, "kpa", "kPa") if pres else None
        if b:
            M("at_pressure_bin", "at pressure bin", b[0], b[1], "Bin")

        company = tags.get("_raman_measurement_device.company", "").strip()
        model = tags.get("_raman_measurement_device.model", "").strip()
        inst = " ".join(x for x in (company, model) if x and x not in ("?", "."))
        if inst:
            M("used_instrument", "used instrument",
              f"class:{_plain_slug(inst)}", inst, "Class")

        optics = tags.get("_raman_measurement_device.optics_type", "").strip()
        if optics and optics not in ("?", "."):
            M("used_optics_type", "used optics type",
              f"class:{_plain_slug(optics)}", optics, "Class")

        # ---- the spectrum, reduced to binned band positions -----------------
        for p in peaks:
            b = _bin("raman_shift", p, _BAND_EDGES, "cm_1", "cm-1")
            if b:
                n_peaks += 1
                M("has_raman_band", "has raman band", b[0], b[1], "Bin")

    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain",
        "provenance", "year", "doi"]).drop_duplicates()
    assert len(df) > 0, "no triples built"
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)

    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()),
                 columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[raman_od] files={len(files)} parsed={n_ok} "
          f"cod-links={n_cod} peaks kept={n_peaks}")
    print(f"  triples={len(df)} entities={len(ent)} relations={len(rels)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_raman_od()
