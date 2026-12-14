"""Harvest the ASAP7 7 nm PREDICTIVE PDK standard-cell libraries into the KG schema.

ASAP7 is an *academic, predictive* 7 nm FinFET PDK from Arizona State University
(L.T. Clark et al., "ASAP7: A 7-nm finFET predictive process design kit",
Microelectronics Journal 53 (2016) 105-115, doi:10.1016/j.mejo.2016.04.006).
It is NOT a real-fab foundry PDK -- the device/timing numbers are predictive
technology models, unlike the silicon-backed sky130 / gf180mcu / ihp_sg13g2 KGs.

Source repositories (BSD-3-Clause, sparse-cloned into ``data/raw/pdk/asap7/``)
--------------------------------------------------------------------------------
    git clone --depth 1 --filter=blob:none --sparse \
        https://github.com/The-OpenROAD-Project/asap7.git asap7
    # the libraries are submodules; each was cloned the same way:
    #   The-OpenROAD-Project/asap7sc7p5t_28   (7.5-track standard cells)
    #   The-OpenROAD-Project/asap7sc6t_26     (6-track standard cells)
    #   The-OpenROAD-Project/asap7_sram_0p0   (SRAM macro banks)
    # then, inside each:  git sparse-checkout set LIB/NLDM LEF   (stdcells)
    #                     git sparse-checkout set generated/LIB generated/LEF (sram)

License (verified by reading the files, not assumed)
----------------------------------------------------
Every ``LICENSE`` file (top repo + all three library submodules) is the verbatim
BSD 3-Clause License ("Copyright 2020/2021/2022 Lawrence T. Clark, Vinay
Vashishtha, or Arizona State University"; the SRAM repo: "Copyright (c) 2023,
The OpenROAD Project").  The grant is also in-band: every NLDM Liberty file
opens with the full BSD-3-Clause text, so the characterization *data* itself,
not merely tooling, is BSD-3-Clause.  BSD-3-Clause is a permissive
redistribution-allowed license (MIT/Apache-class), on the permitted side of
the harvest conventions 6.

What is extracted, and from which files
---------------------------------------
A. ``asap7sc7p5t_28/LIB/NLDM/*_TT_nldm_*.lib.7z`` (20 files) and
   ``asap7sc6t_26/LIB/NLDM/*_TT_nldm_*.lib.7z`` (24 files) -- NLDM Liberty
   timing libraries, **typical-typical corner only** (the FF/SS decks carry the
   same cells with shifted numbers; parsing all three would emit three
   near-identical copies of every fact).  Cell name, area (um2), pins with
   direction, and timing-arc delay tables.
B. ``asap7sc7p5t_28/LIB/NLDM/IO_cell/asap7_IOCELLBUF*_TT.lib`` -- the two
   antenna IO buffer cells, plain-text Liberty, TT corner.
C. ``asap7_sram_0p0/generated/LIB/srambank_*.lib`` (36 files) -- SRAM macro
   banks, one Liberty per macro (single PVT: TT/0.7V/25C per header).
The Liberty payloads are 7-zip compressed; they are decompressed with py7zr
into ``_nldm_cache/`` next to the raw clones (cache reused across runs).

Modelling (the target schema)
-------------------------------------------
    cell --in_library-->      lib:{asap7sc7p5t_28 | asap7sc6t_26 | asap7_sram_0p0}
    lib  --implements_node--> class:technode/asap7
    cell --has_function-->    class:function/<slug>   (name root, drive stripped)
    cell --has_area_bin-->    bin:area_*_um2
    cell --has_delay_bin-->   bin:delay_*_ps
    cell --has_pin-->         pin:<cell>/<pin>
plus three supporting relations parsed from the same real data (they keep pin
nodes and the ASAP7 naming convention relational instead of degree-1):
    pin  --has_pin_direction--> class:pin_direction/<input|output|inout>
    cell --has_vt_flavor-->     class:vt/<rvt|lvt|slvt|sramvt>   (_R/_L/_SL/_SRAM)
    cell --has_drive_strength--> class:drive/x<n>                 (e.g. AND2x2)

Delay metric (documented per the harvest conventions 3)
--------------------------------------------
Per cell: the mean over all delay arcs (``cell_rise`` / ``cell_fall`` tables;
setup/hold ``*_constraint`` and ``*_transition`` tables are NOT delays and are
excluded) of the table value at the smallest input-slew x smallest output-load
index point -- i.e. the intrinsic per-arc delay -- at the TT corner, converted
to picoseconds via each library's declared ``time_unit`` (stdcells 1ps, SRAM
1ns).  Sequential cells' clk->Q arcs and SRAM clk->dataout access arcs are
exactly what these tables hold.

Binning (the harvest conventions 3): **quartiles**, as mandated for this KG.  Area (um2)
and delay (ps) are each binned into quartiles of their own distribution over
all harvested cells (interior edges rounded to 4 significant digits; outer
edges exact).  The edge values are printed at run time and embedded in the bin
ids, so the binning is reproducible from the data alone.

Not extracted, and why
----------------------
* FF/SS corner decks and the CCS/AOCV/statistical libraries -- same cells,
  shifted numbers; would only replicate every fact (the harvest conventions 5-style
  redundancy).
* The full NLDM lookup tables (7x7 slew x load grids) -- swept curves, the
  "pure swept data" case of the harvest conventions 6; only the intrinsic-delay scalar
  summarised above is kept.
* LEF cell abstracts / techlef -- geometry rectangles; the target schema for
  this KG is the cell-library level, and cell area already comes from Liberty.
* ``asap7_pdk_r1p7`` (device models) and ``asap7sc7p5t_27`` (superseded rev)
  submodules were not cloned.

New entity prefixes beyond the spec's list (reported): ``lib:``, ``pin:``,
``cell:`` (``cell:`` already in use by ihp_sg13g2/gf180mcu).

Run:
    python -m data_pipeline.harvest_asap7
"""
from __future__ import annotations

import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data_pipeline.schema import Triple, triples_to_frame, write_processed
from data_pipeline.parsers import pdk_common as P

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
ROOT = os.path.join(DATA_ROOT, "raw", "pdk", "asap7")
CACHE = os.path.join(ROOT, "_nldm_cache")
OUT = os.path.join(DATA_ROOT, "processed", "asap7")

KG = "asap7"
TECHNODE_ID = "class:technode/asap7"
TECHNODE_TXT = "ASAP7 7 nm predictive FinFET technology node"

# library slug -> (human text, [liberty file globs relative to ROOT])
LIBS = {
    "asap7sc7p5t_28": (
        "ASAP7 7.5-track standard-cell library (asap7sc7p5t rev 28)",
        ["asap7sc7p5t_28/LIB/NLDM/*_TT_nldm_*.lib.7z",
         "asap7sc7p5t_28/LIB/NLDM/IO_cell/*_TT.lib"],
    ),
    "asap7sc6t_26": (
        "ASAP7 6-track standard-cell library (asap7sc6t rev 26)",
        ["asap7sc6t_26/LIB/NLDM/*_TT_nldm_*.lib.7z"],
    ),
    "asap7_sram_0p0": (
        "ASAP7 SRAM macro library (asap7_sram rev 0p0)",
        ["asap7_sram_0p0/generated/LIB/srambank_*.lib"],
    ),
}

T: list[Triple] = []


def add_r(h, htxt, hty, rid, t, ttxt, tty, prov):
    T.append(Triple(h, rid, t, htxt, rid.replace("_", " "), ttxt, hty, tty,
                    KG, prov))


# ---------------------------------------------------------------------------
# Liberty text access (the stdcell NLDM decks ship 7-zip compressed)
# ---------------------------------------------------------------------------
def liberty_text(path: str) -> str:
    if not path.endswith(".7z"):
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    os.makedirs(CACHE, exist_ok=True)
    inner = os.path.basename(path)[:-3]           # strip ".7z"
    cached = os.path.join(CACHE, inner)
    if not os.path.exists(cached):
        import py7zr
        with py7zr.SevenZipFile(path) as z:
            z.extractall(path=CACHE)
    with open(cached, encoding="utf-8", errors="replace") as f:
        return f.read()


# ---------------------------------------------------------------------------
# Liberty parsing (regex + brace-depth slicing; no full grammar needed for
# the cell/area/pin/delay subset we extract)
# ---------------------------------------------------------------------------
_CELL_OPEN = re.compile(r"^\s*cell\s*\(\s*\"?([A-Za-z0-9_]+)\"?\s*\)\s*\{")
_TIME_UNIT = re.compile(r"time_unit\s*:\s*\"?1\s*(ps|ns)\"?")
# NB: the INVBUF 220122 decks write "area : X" with no trailing semicolon
_AREA = re.compile(r"^\s*area\s*:\s*([\d.eE+-]+)\s*;?\s*$", re.M)
_PIN = re.compile(r"^(\s*)(pin|bus)\s*\(\s*\"?([A-Za-z0-9_\[\]]+)\"?\s*\)", re.M)
# "internal" marks Liberty internal nodes of sequential cells (e.g. the IQ
# node of ICG/DFF cells) -- not interface pins; they are dropped below.
_DIRECTION = re.compile(r"direction\s*:\s*(input|output|inout|internal)")
# a delay table: cell_rise/cell_fall header, then (index_* lines,) then the
# first row of values -- capture its first number (min slew x min load point).
_DELAY_HEAD = re.compile(
    r"\b(?:cell_rise|cell_fall)\s*\([^)]*\)\s*\{[^{}]*?"
    r"values\s*\(\s*\\?\s*\n?\s*\"\s*([-\d.eE+]+)", re.S)
# cell name grammar: <FUNC><drive>_ASAP7_<track>_<VT>
_NAME = re.compile(r"^([A-Za-z0-9]+?)(x(?:\d+p\d+|p\d+|\d+))?_ASAP7_(75t|6t)_(R|L|SL|SRAM)$")
_VT_TXT = {"R": ("vt/rvt", "regular-Vt (RVT)"),
           "L": ("vt/lvt", "low-Vt (LVT)"),
           "SL": ("vt/slvt", "super-low-Vt (SLVT)"),
           "SRAM": ("vt/sramvt", "SRAM-Vt periphery")}


def iter_cells(text: str):
    """Yield (cell_name, cell_body_text) for each top-level cell group."""
    lines = text.splitlines(keepends=True)
    i, n = 0, len(lines)
    while i < n:
        m = _CELL_OPEN.match(lines[i])
        if not m:
            i += 1
            continue
        depth = lines[i].count("{") - lines[i].count("}")
        j = i + 1
        while j < n and depth > 0:
            depth += lines[j].count("{") - lines[j].count("}")
            j += 1
        yield m.group(1), "".join(lines[i:j])
        i = j


def parse_liberty(path: str):
    """Return (unit_scale_to_ps, [(cell, area, delay_ps|None, [(pin, dir)])])."""
    text = liberty_text(path)
    mu = _TIME_UNIT.search(text)
    scale = {"ps": 1.0, "ns": 1000.0}[mu.group(1)] if mu else 1.0
    out = []
    for name, body in iter_cells(text):
        am = _AREA.search(body)
        area = float(am.group(1)) if am else None
        delays = [float(v) for v in _DELAY_HEAD.findall(body)]
        delay = (sum(delays) / len(delays)) * scale if delays else None
        pins = []
        pms = list(_PIN.finditer(body))
        # bus member pins (pin blocks nested inside a bus block) restate the
        # parent bus bit-by-bit; keep the bus-level pin only.
        bus_spans = []
        for pm in pms:
            if pm.group(2) == "bus":
                depth, j = 0, body.index("{", pm.end())
                k = j
                while k < len(body):
                    if body[k] == "{":
                        depth += 1
                    elif body[k] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    k += 1
                bus_spans.append((pm.start(), k))
        for k, pm in enumerate(pms):
            if pm.group(2) == "pin" and any(a < pm.start() <= b for a, b in bus_spans):
                continue
            seg = body[pm.end(): pms[k + 1].start() if k + 1 < len(pms)
                       else len(body)][:600]
            dm = _DIRECTION.search(seg)
            direction = dm.group(1) if dm else None
            if direction == "internal":
                continue                     # internal node, not a cell pin
            pins.append((pm.group(3), direction))
        out.append((name, area, delay, pins))
    return out


# ---------------------------------------------------------------------------
# quartile binning (mandated for this KG; the harvest conventions 3 allows quantiles)
# ---------------------------------------------------------------------------
def _round_sig(x: float, sig: int = 4) -> float:
    if x == 0:
        return 0.0
    from math import floor, log10
    return round(x, -int(floor(log10(abs(x)))) + sig - 1)


def quartile_edges(values: list[float]) -> list[float]:
    import numpy as np
    q = np.quantile(np.asarray(values, dtype=float), [0, 0.25, 0.5, 0.75, 1.0])
    edges = [float(q[0])] + [_round_sig(float(v)) for v in q[1:4]] + [float(q[4])]
    # strictly increasing (guards against degenerate quartiles)
    dedup = [edges[0]]
    for e in edges[1:]:
        if e > dedup[-1]:
            dedup.append(e)
    return dedup


def main():
    for lib in LIBS:
        if not os.path.isdir(os.path.join(ROOT, lib)):
            sys.exit(f"[asap7] missing raw clone {os.path.join(ROOT, lib)} -- "
                     f"see module docstring for the git commands")

    # ---- pass 1: parse every Liberty file --------------------------------
    cells = {}      # cell name -> dict(lib, area, delay, pins, prov)
    for lib, (_, globs) in LIBS.items():
        paths = sorted(p for g in globs for p in glob.glob(os.path.join(ROOT, g)))
        if not paths:
            sys.exit(f"[asap7] no Liberty files matched for {lib}")
        for path in paths:
            rel = os.path.relpath(path, ROOT)
            for name, area, delay, pins in parse_liberty(path):
                if name in cells:      # same cell in a second TT deck: keep first
                    continue
                cells[name] = dict(lib=lib, area=area, delay=delay, pins=pins,
                                   prov=f"asap7:{rel}#{name}")
        print(f"[asap7] {lib}: {len(paths)} Liberty files")
    print(f"[asap7] {len(cells)} cells total")

    # ---- pass 2: quartile edges over the whole KG ------------------------
    areas = [c["area"] for c in cells.values() if c["area"] is not None]
    delays = [c["delay"] for c in cells.values() if c["delay"] is not None]
    a_edges = quartile_edges(areas)
    d_edges = quartile_edges(delays)
    print(f"[asap7] area quartile edges (um2): {a_edges}")
    print(f"[asap7] delay quartile edges (ps): {d_edges}")

    # ---- pass 3: emit triples --------------------------------------------
    for lib, (ltxt, _) in LIBS.items():
        lid = P.mk("lib", lib)
        add_r(lid, ltxt, "CellLibrary", "implements_node",
              TECHNODE_ID, TECHNODE_TXT, "Class", f"asap7:{lib}/LICENSE")

    for name, c in sorted(cells.items()):
        cid = P.mk("cell", name)
        prov = c["prov"]
        lid = P.mk("lib", c["lib"])
        ltxt = LIBS[c["lib"]][0]
        add_r(cid, name, "Cell", "in_library", lid, ltxt, "CellLibrary", prov)

        # function class from the cell-name root (ASAP7 naming convention);
        # SRAM macros are all srambank_<words>x<bits>x<muxf>_6t122.
        nm = _NAME.match(name)
        if nm:
            func = nm.group(1).lower()
            add_r(cid, name, "Cell", "has_function", f"class:function/{func}",
                  func.upper() + " logic function", "Class", prov)
            if nm.group(2):
                drv = nm.group(2).lower()
                add_r(cid, name, "Cell", "has_drive_strength",
                      f"class:drive/{drv}", f"drive strength {drv}", "Class", prov)
            vt_id, vt_txt = _VT_TXT[nm.group(4)]
            add_r(cid, name, "Cell", "has_vt_flavor", f"class:{vt_id}", vt_txt,
                  "Class", prov)
        elif name.startswith("srambank_"):
            add_r(cid, name, "Cell", "has_function", "class:function/srambank",
                  "SRAM memory bank", "Class", prov)
        else:                                     # the two IO antenna buffers
            func = P.norm_id(name)
            add_r(cid, name, "Cell", "has_function", f"class:function/{func}",
                  name + " IO cell", "Class", prov)

        if c["area"] is not None:
            b = P.bin_value("area", c["area"], a_edges, "um2", "um2")
            if b:
                add_r(cid, name, "Cell", "has_area_bin", b[0], b[1], "Bin", prov)
        if c["delay"] is not None:
            b = P.bin_value("delay", c["delay"], d_edges, "ps", "ps")
            if b:
                add_r(cid, name, "Cell", "has_delay_bin", b[0], b[1], "Bin", prov)

        for pin, direction in c["pins"]:
            pid = P.mk("pin", f"{name}/{pin}")
            ptxt = f"pin {pin} of {name}"
            add_r(cid, name, "Cell", "has_pin", pid, ptxt, "Pin", prov)
            if direction:
                add_r(pid, ptxt, "Pin", "has_pin_direction",
                      f"class:pin_direction/{direction}", f"{direction} pin",
                      "Class", prov)

    df = triples_to_frame(T)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    stats = write_processed(df, OUT)
    print(f"[asap7] {stats}")
    print(f"[asap7] relations: {sorted(df.relation_id.unique())}")


if __name__ == "__main__":
    main()
