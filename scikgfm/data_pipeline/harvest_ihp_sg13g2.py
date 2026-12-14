"""Harvest the IHP SG13G2 SiGe BiCMOS open PDK into the unified KG schema.

Source repository (Apache-2.0, shallow-cloned into ``data/raw/pdk/``)
-----------------------------------------------------------------------
    git clone --depth 1 https://github.com/IHP-GmbH/IHP-Open-PDK.git ihp

License (verified by reading the files, not assumed)
----------------------------------------------------
``ihp/LICENSE`` is the verbatim Apache License 2.0 and ``README.md`` states:
"The IHP Open Source PDK is released under the Apache 2.0 license ...
Copyright 2025 IHP PDK Authors".  788 files in the repository carry the grant
in-band, including the Liberty and model libraries, so the characterization
and model *data* -- not just tooling -- is Apache-2.0.  Apache-2.0 is on the
the harvest conventions permitted list.

What is extracted, and from which files
---------------------------------------
A. ``libs.tech/netgen/ihp-sg13g2_setup.tcl`` -- the flat ``lappend devices``
   list, the closest thing to a canonical device manifest; cross-checked
   against ``libs.tech/xschem/sg13g2_pr/*.sym`` (schematic symbols, which add
   the inductors netgen omits) and the ``extract_devices(...)`` calls in
   ``libs.tech/klayout/tech/lvs/rule_decks/*_extraction.lvs``.
B. ``libs.tech/ngspice/models/*.lib`` -- compact models.  SG13G2 uses
   **PSP 103.6** for MOS, **VBIC rev 1.15** for the SiGe HBTs, ``r3_cmc`` for
   resistors and ``mosvar`` for the varactor (no BSIM4 anywhere).  Model
   formulation and the stated validity ranges ("Temp: -40C - +125C") come
   from the model file headers.
C. ``libs.tech/ngspice/models/corner*.lib`` -- ``.LIB <name> ... .ENDL``
   corner sections.  Naming is not uniform across device classes: MOS and
   diodes use tt/ss/ff/sf/fs, while HBT / resistors / capacitors use
   typ/wcs/bcs.  Both are mapped onto the shared corner vocabulary.
D. ``libs.tech/klayout/tech/drc/rule_decks/sg13g2_tech_default.json`` -- every
   DRC numeric as ``"<LAYER>_<letter>": <micrometres>``; the rule *semantics*
   (min width vs space vs enclosure, and the prose) are recovered from the
   Ruby DRC decks in ``.../rule_decks/{feol,beol}/*.drc``.
E. ``libs.ref/sg13g2_stdcell/lef/sg13g2_tech.lef`` -- the layer stack with
   WIDTH / SPACING / AREA / PITCH / THICKNESS / RESISTANCE.
F. ``libs.ref/sg13g2_stdcell/cdl/sg13g2_stdcell.cdl`` -- 84 standard cells as
   SPICE subcircuits, giving cell -> device edges with instance geometry.
G. ``libs.ref/*/lib/*.lib`` filenames -- Liberty PVT corners
   (``<lib>_<corner>_<V>V[_<ioV>V]_<T>C.lib``) for stdcell / IO / SRAM.
H. ``libs.doc/meas/**/*.mdm`` -- 1535 IC-CAP measurement files: real silicon
   characterization of LV/HV NMOS and PMOS, SiGe HBTs and the pnpMPA, with
   lot / wafer / module / geometry / temperature metadata in the header.

The .mdm files (the harvest conventions 4, 5 and 6 all bear on these)
-----------------------------------------------------------
Each ``.mdm`` is a *swept curve* (e.g. dc_idvg sweeps Vg x Vb x Vd and records
Id, Ig, Ib, Is over tens of thousands of points).  Emitting one triple per
sweep point would be exactly the fabricated redundancy the harvest conventions 5 and 6
forbid, so **no per-point triples are emitted**.  Instead each file becomes
ONE reified measurement event carrying its conditions (temperature bin,
device geometry bins, lot/wafer sample, technology, method), plus one
sub-event per measured output channel holding the maximum magnitude reached
over the sweep -- a single scalar summary per (file, channel).

Binning (the harvest conventions 3)
------------------------
Physically meaningful edges, never quantiles -- see ``parsers/pdk_common.py``.

New entity prefixes beyond the spec's list (reported): ``model:``, ``layer:``,
``rule:``, ``cell:``.  ``samp:`` (standard) is used for the wafer lots.

Run:
    python -m data_pipeline.harvest_ihp_sg13g2
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data_pipeline.schema import Triple, triples_to_frame, write_processed
from data_pipeline.parsers import pdk_common as P

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
ROOT = os.path.join(DATA_ROOT, "raw", "pdk", "ihp", "ihp-sg13g2")
OUT = os.path.join(DATA_ROOT, "processed", "ihp_sg13g2")

TECH = os.path.join(ROOT, "libs.tech")
REF = os.path.join(ROOT, "libs.ref")
MEAS = os.path.join(ROOT, "libs.doc", "meas")
NGMODELS = os.path.join(TECH, "ngspice", "models")
DRC_DECKS = os.path.join(TECH, "klayout", "tech", "drc", "rule_decks")
DRC_JSON = os.path.join(DRC_DECKS, "sg13g2_tech_default.json")
TECH_LEF = os.path.join(REF, "sg13g2_stdcell", "lef", "sg13g2_tech.lef")
STDCELL_CDL = os.path.join(REF, "sg13g2_stdcell", "cdl", "sg13g2_stdcell.cdl")

KG = "ihp_sg13g2"
PROC_ID, PROC_TXT = "proc:ihp_sg13g2", "IHP SG13G2 130nm SiGe BiCMOS process"

T: list[Triple] = []


def add_r(h, htxt, hty, rid, t, ttxt, tty, prov):
    T.append(Triple(h, rid, t, htxt, rid.replace("_", " "), ttxt, hty, tty,
                    KG, prov))


# ---------------------------------------------------------------------------
# SPICE-suffixed number parsing ("5.000u", "130.0n", "1.12u")
# ---------------------------------------------------------------------------
_SUFFIX = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "m": 1e-3, "u": 1e-6,
           "n": 1e-9, "p": 1e-12, "f": 1e-15, "a": 1e-18}
_SPNUM = re.compile(r"^\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*([a-zA-Z]*)\s*$")


def spice_num(s):
    m = _SPNUM.match(str(s))
    if not m:
        return None
    try:
        v = float(m.group(1))
    except ValueError:
        return None
    suf = m.group(2).lower()
    if not suf:
        return v
    if suf.startswith("meg"):
        return v * 1e6
    return v * _SUFFIX.get(suf[0], 1.0)


# ---------------------------------------------------------------------------
# A. device catalog
# ---------------------------------------------------------------------------
_DEV_CATEGORY = [
    (r"^sg13_(lv|hv)_(rf_)?nmos$", "nmos", "n-channel MOSFET"),
    (r"^sg13_(lv|hv)_(rf_)?pmos$", "pmos", "p-channel MOSFET"),
    (r"^nmos", "nmos", "n-channel MOSFET"),
    (r"^npn", "sige_hbt", "SiGe heterojunction bipolar transistor"),
    (r"^pnp", "pnp_bjt", "PNP bipolar transistor"),
    (r"varicap|svaricap", "varactor", "varactor"),
    (r"^r(sil|ppd|high)$|^rm\d+$|^rparasitic$", "resistor", "resistor"),
    (r"^cap_|^cparasitic$", "capacitor", "capacitor"),
    (r"antenna|^schottky|^diodev", "diode", "diode"),
    (r"^inductor", "inductor", "inductor"),
    (r"tap1$", "substrate_tap", "substrate/well tap"),
    (r"^nmoscl", "current_limiter", "current-limiter device"),
    (r"^bondpad$|^isolbox$|^sub$", "structure", "layout structure"),
    (r"^scr1$", "esd_device", "ESD protection device"),
]
devices: set[str] = set()


def _dev_family(name: str) -> str | None:
    for pat, key, _ in _DEV_CATEGORY:
        if re.search(pat, name, re.I):
            return key
    return None


def harvest_devices():
    found: dict[str, str] = {}     # lowercase name -> provenance

    tcl = os.path.join(TECH, "netgen", "ihp-sg13g2_setup.tcl")
    if os.path.exists(tcl):
        with open(tcl, encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(r"^lappend\s+devices\s+(\S+)", line.strip())
                if m:
                    found.setdefault(m.group(1).lower(),
                                     "ihp_sg13g2:libs.tech/netgen/ihp-sg13g2_setup.tcl")

    for sym in sorted(glob.glob(os.path.join(TECH, "xschem", "sg13g2_pr", "*.sym"))):
        nm = os.path.splitext(os.path.basename(sym))[0].lower()
        if nm.startswith("annotate_") or nm == "gallery":
            continue
        found.setdefault(nm, f"ihp_sg13g2:libs.tech/xschem/sg13g2_pr/{nm}.sym")

    for lvs in sorted(glob.glob(os.path.join(TECH, "klayout", "tech", "lvs",
                                             "rule_decks", "*_extraction.lvs"))):
        with open(lvs, encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.search(r"extract_devices\(\s*\w+\(\s*'([^']+)'", line)
                if m:
                    found.setdefault(m.group(1).lower(),
                                     f"ihp_sg13g2:{os.path.relpath(lvs, ROOT)}")

    for name, prov in sorted(found.items()):
        devices.add(name)
        dev_id = P.mk("dev", name)
        add_r(PROC_ID, PROC_TXT, "Process", "provides_device", dev_id, name,
              "Device", prov)
        fam = _dev_family(name)
        if fam:
            txt = next(t for p, k, t in _DEV_CATEGORY if k == fam)
            add_r(dev_id, name, "Device", "has_device_category",
                  f"class:{fam}", txt, "Class", prov)
        # SG13G2 encodes the voltage class in the device name (lv / hv)
        if re.search(r"_lv_", name):
            add_r(dev_id, name, "Device", "belongs_to_voltage_class",
                  "class:low_voltage_device", "low-voltage device", "Class", prov)
            cid, ctxt = P.voltage_domain_class(1.2)
            add_r(dev_id, name, "Device", "implemented_in_voltage_domain",
                  cid, ctxt, "Class", prov)
        elif re.search(r"_hv_", name):
            add_r(dev_id, name, "Device", "belongs_to_voltage_class",
                  "class:high_voltage_device", "high-voltage device", "Class", prov)
            cid, ctxt = P.voltage_domain_class(3.3)
            add_r(dev_id, name, "Device", "implemented_in_voltage_domain",
                  cid, ctxt, "Class", prov)
        if re.search(r"_rf_|^rf", name):
            add_r(dev_id, name, "Device", "has_device_role",
                  "class:rf_device", "RF-characterized device", "Class", prov)
    print(f"[ihp_sg13g2] {len(devices)} devices")


# ---------------------------------------------------------------------------
# B. compact models
# ---------------------------------------------------------------------------
_MODEL_FORMULATION = [
    (r"PSP\s*103", "psp103", "PSP 103 compact model"),
    (r"VBIC", "vbic", "VBIC bipolar model"),
    (r"HICUM", "hicum", "HICUM bipolar model"),
    (r"r3_cmc", "r3_cmc", "r3_cmc resistor model"),
    (r"mosvar", "mosvar", "mosvar varactor model"),
]
model_family: dict[str, str] = {}     # model name -> family key (mos/hbt/res/cap/dio)


def _model_family_of(name: str) -> str | None:
    n = name.lower()
    if re.search(r"(lv|hv)_(n|p)mos|^nmos|^pmos", n):
        return "mos"
    if n.startswith("npn") or n.startswith("pnp"):
        return "hbt"
    if re.match(r"^r(sil|ppd|high)|^rm\d|^rparasitic", n):
        return "res"
    if n.startswith("cap_") or n.startswith("cparasitic") or "cmim" in n:
        return "cap"
    if "antenna" in n or n.startswith("schottky") or n.startswith("diodev"):
        return "dio"
    return None


def harvest_models():
    n = 0
    for path in sorted(glob.glob(os.path.join(NGMODELS, "*.lib"))):
        fn = os.path.basename(path)
        if fn.lower().startswith("corner"):
            continue
        rel = f"ihp_sg13g2:libs.tech/ngspice/models/{fn}"
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()

        # formulation is declared in the header comment block
        formul = None
        head = text[:4000]
        for pat, key, txt in _MODEL_FORMULATION:
            if re.search(pat, head, re.I):
                formul = (key, txt)
                break
        # Validity temperature range. Two spellings occur, and the degree sign
        # is latin-1 encoded in some files, so allow a few non-digit bytes
        # between the number and the "C":
        #     "* Temp: -40<deg>C - +125<deg>C"
        #     "* Temperature range: -40C ... +125C"
        trange = re.search(
            r"^\*\s*(?:Temp|Temperature range)\s*:\s*"
            r"([-+]?\d+)\D{0,3}C\s*(?:-|\.{2,})\s*([-+]?\d+)\D{0,3}C",
            text, re.M)

        names = set(re.findall(r"^\.subckt\s+(\S+)", text, re.M | re.I))
        names |= set(re.findall(r"^\.model\s+(\S+)\s+\S+", text, re.M | re.I))
        for name in sorted(names):
            mid = P.mk("model", name)
            fam = _model_family_of(name)
            if fam:
                model_family[name] = fam
            if formul:
                add_r(mid, name, "Model", "has_model_formulation",
                      f"class:{formul[0]}", formul[1], "Class", rel)
            if trange:
                for edge in (float(trange.group(1)), float(trange.group(2))):
                    b = P.bin_temperature(edge)
                    if b:
                        add_r(mid, name, "Model", "valid_at_temperature_bin",
                              b[0], b[1], "Bin", rel)
            # a device of the same name gets the has_compact_model edge
            if name.lower() in devices:
                add_r(P.mk("dev", name.lower()), name.lower(), "Device",
                      "has_compact_model", mid, name, "Model", rel)
            n += 1
    print(f"[ihp_sg13g2] {n} compact-model declarations")


# ---------------------------------------------------------------------------
# C. corner sections
# ---------------------------------------------------------------------------
# SG13G2 uses two different corner vocabularies; both map onto ours.
_CORNER_TOKEN = {
    "tt": "tt", "ss": "ss", "ff": "ff", "sf": "sf", "fs": "fs",
    "typ": "tt", "wcs": "ss", "bcs": "ff",
}
_SECT_FAMILY = {"mos": "mos", "hbt": "hbt", "res": "res", "cap": "cap",
                "dio": "dio"}


def harvest_corners():
    n = 0
    for path in sorted(glob.glob(os.path.join(NGMODELS, "corner*.lib"))):
        fn = os.path.basename(path)
        rel = f"ihp_sg13g2:libs.tech/ngspice/models/{fn}"
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(r"^\s*\.LIB\s+(\w+)\s*$", line, re.I)
                if not m:
                    continue
                sect = m.group(1).lower()
                parts = sect.split("_")
                fam = _SECT_FAMILY.get(parts[0])
                if not fam or len(parts) < 2:
                    continue
                tok = _CORNER_TOKEN.get(parts[1])
                mode = parts[2] if len(parts) > 2 else None
                if not tok:
                    continue
                cid, ctxt = P.corner_node(tok)
                add_r(PROC_ID, PROC_TXT, "Process", "defines_corner",
                      cid, ctxt, "Class", rel)
                # attach the corner to every model of that device family
                for mname, mfam in model_family.items():
                    if mfam != fam:
                        continue
                    mid = P.mk("model", mname)
                    add_r(mid, mname, "Model", "valid_at_corner", cid, ctxt,
                          "Class", rel)
                    if mode in ("stat", "mismatch"):
                        add_r(mid, mname, "Model", "supports_model_mode",
                              f"class:{mode}",
                              "statistical model" if mode == "stat" else "mismatch model",
                              "Class", rel)
                    n += 1
    print(f"[ihp_sg13g2] {n} model->corner edges")


# ---------------------------------------------------------------------------
# D. DRC rules: numerics from JSON, semantics from the Ruby decks
# ---------------------------------------------------------------------------
_PRED_FROM_METHOD = {
    "width": ("min_width", "minimum width"),
    "space": ("min_spacing", "minimum spacing"),
    "sep": ("min_separation", "minimum separation"),
    "notch": ("min_notch", "minimum notch"),
    "enclosing": ("min_enclosure", "minimum enclosure"),
    "overlap": ("min_overlap", "minimum overlap"),
    "area": ("min_area", "minimum area"),
}


def _rule_semantics() -> dict[str, tuple[str, str]]:
    """Map JSON rule key -> (predicate class, prose) by reading the DRC decks."""
    out: dict[str, tuple[str, str]] = {}
    for path in glob.glob(os.path.join(DRC_DECKS, "**", "*.drc"), recursive=True):
        last_prose = None
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                s = line.strip()
                cm = re.match(r"^#\s*Rule\s+([\w.]+)\s*:\s*(.+)$", s)
                if cm:
                    last_prose = cm.group(2).strip()
                    continue
                bind = re.search(r"drc_rules\['(\w+)'\]", s)
                meth = re.search(r"\.(width|space|sep|notch|enclosing|overlap|area)\(", s)
                if bind:
                    key = bind.group(1)
                    pred = _PRED_FROM_METHOD.get(meth.group(1)) if meth else None
                    prev = out.get(key)
                    if prev is None or (pred and prev[0] == ""):
                        out[key] = (pred[0] if pred else (prev[0] if prev else ""),
                                    last_prose or (prev[1] if prev else ""))
                    continue
                if meth and last_prose:
                    continue
    return out


def harvest_rules():
    if not os.path.exists(DRC_JSON):
        print("[ihp_sg13g2] WARN: DRC rule JSON missing")
        return
    with open(DRC_JSON, encoding="utf-8", errors="replace") as f:
        doc = json.load(f)
    rules = doc.get("drc_rules", {})
    sem = _rule_semantics()
    prov_base = "ihp_sg13g2:libs.tech/klayout/tech/drc/rule_decks/sg13g2_tech_default.json"
    n = 0
    for key, val in rules.items():
        if key == "grid" or not isinstance(val, (int, float)):
            continue
        # "<LAYER>_<letter>" -- the layer is the part before the first underscore
        parts = key.split("_", 1)
        if len(parts) != 2:
            continue
        layer = parts[0]
        prov = f"{prov_base}#{key}"
        lid = P.mk("layer", layer)
        add_r(PROC_ID, PROC_TXT, "Process", "defines_layer", lid, layer,
              "Layer", prov)
        rid = P.mk("rule", f"sg13g2_{key}")
        pred, prose = sem.get(key, ("", ""))
        rtxt = f"{key}: {prose[:120]}" if prose else key
        add_r(lid, layer, "Layer", "constrained_by", rid, rtxt, "Rule", prov)
        if pred:
            add_r(rid, rtxt, "Rule", "has_rule_type", f"class:{pred}",
                  pred.replace("_", " "), "Class", prov)
        b = P.bin_dimension(float(val))
        if b:
            add_r(rid, rtxt, "Rule", "has_rule_value_bin", b[0], b[1], "Bin",
                  prov)
        n += 1
    print(f"[ihp_sg13g2] {n} DRC rules ({len(sem)} with recovered semantics)")


# ---------------------------------------------------------------------------
# E. technology LEF layer stack
# ---------------------------------------------------------------------------
_LEF_RULES = {
    "WIDTH": ("min_width", "minimum width", "dim"),
    "MAXWIDTH": ("max_width", "maximum width", "dim"),
    "SPACING": ("min_spacing", "minimum spacing", "dim"),
    "AREA": ("min_area", "minimum area", "area"),
    "PITCH": ("routing_pitch", "routing pitch", "dim"),
}


def harvest_tech_lef():
    if not os.path.exists(TECH_LEF):
        print("[ihp_sg13g2] WARN: tech LEF missing")
        return
    prov_base = "ihp_sg13g2:libs.ref/sg13g2_stdcell/lef/sg13g2_tech.lef"
    layer = None
    n_layer = n_rule = 0
    with open(TECH_LEF, encoding="utf-8", errors="replace") as f:
        for ln, line in enumerate(f, start=1):
            s = line.strip()
            m = re.match(r"^LAYER\s+(\S+)\s*$", s)
            if m:
                layer = m.group(1)
                add_r(PROC_ID, PROC_TXT, "Process", "defines_layer",
                      P.mk("layer", layer), layer, "Layer", f"{prov_base}#{ln}")
                n_layer += 1
                continue
            if layer and re.match(rf"^END\s+{re.escape(layer)}\s*$", s):
                layer = None
                continue
            if not layer:
                continue
            lid = P.mk("layer", layer)
            prov = f"{prov_base}#{ln}"
            tm = re.match(r"^TYPE\s+(\w+)\s*;", s)
            if tm:
                add_r(lid, layer, "Layer", "has_layer_type",
                      f"class:{tm.group(1).lower()}_layer",
                      f"{tm.group(1).lower()} layer", "Class", prov)
                continue
            dm = re.match(r"^DIRECTION\s+(\w+)\s*;", s)
            if dm:
                add_r(lid, layer, "Layer", "has_routing_direction",
                      f"class:{dm.group(1).lower()}", dm.group(1).lower(),
                      "Class", prov)
                continue
            rm = re.match(r"^RESISTANCE\s+RPERSQ\s+([\d.eE+-]+)\s*;", s)
            if rm:
                b = P.bin_decade("sheet_resistance", float(rm.group(1)), "ohm/sq")
                if b:
                    add_r(lid, layer, "Layer", "has_sheet_resistance_bin",
                          b[0], b[1], "Bin", prov)
                continue
            th = re.match(r"^THICKNESS\s+([\d.eE+-]+)\s*;", s)
            if th:
                b = P.bin_dimension(float(th.group(1)), "thickness")
                if b:
                    add_r(lid, layer, "Layer", "has_thickness_bin",
                          b[0], b[1], "Bin", prov)
                continue
            cm = re.match(r"^(\w+)\s+([\d.eE+-]+)\s*;", s)
            if not cm:
                continue
            key, val = cm.group(1).upper(), float(cm.group(2))
            if key not in _LEF_RULES:
                continue
            suffix, pred, kind = _LEF_RULES[key]
            rid = P.mk("rule", f"sg13g2_lef_{layer}_{suffix}")
            rtxt = f"{layer} {pred}"
            add_r(lid, layer, "Layer", "constrained_by", rid, rtxt, "Rule", prov)
            add_r(rid, rtxt, "Rule", "has_rule_type", f"class:{suffix}", pred,
                  "Class", prov)
            b = (P.bin_value("area", val, [0, 0.01, 0.1, 1, 10, float("inf")],
                             "um2", "um2") if kind == "area"
                 else P.bin_dimension(val))
            if b:
                add_r(rid, rtxt, "Rule", "has_rule_value_bin", b[0], b[1],
                      "Bin", prov)
            n_rule += 1
    print(f"[ihp_sg13g2] tech LEF: {n_layer} layers, {n_rule} rules")


# ---------------------------------------------------------------------------
# F. standard cells -> devices
# ---------------------------------------------------------------------------
_SUBCKT = re.compile(r"^\.SUBCKT\s+(\S+)", re.I)
_MOSINST = re.compile(
    r"^M\S+\s+(?:\S+\s+){4}(\S+)\s+.*?\bw=(\S+)\s+l=(\S+)", re.I)


def harvest_cells():
    if not os.path.exists(STDCELL_CDL):
        print("[ihp_sg13g2] WARN: stdcell CDL missing")
        return
    prov = "ihp_sg13g2:libs.ref/sg13g2_stdcell/cdl/sg13g2_stdcell.cdl"
    cur = None
    n_cell = n_edge = 0
    with open(STDCELL_CDL, encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            m = _SUBCKT.match(s)
            if m:
                cur = m.group(1)
                add_r(PROC_ID, PROC_TXT, "Process", "provides_cell",
                      P.mk("cell", cur), cur, "Cell", prov)
                n_cell += 1
                continue
            if s.upper().startswith(".ENDS"):
                cur = None
                continue
            if cur is None:
                continue
            im = _MOSINST.match(s)
            if not im:
                continue
            dev, w, l = im.group(1).lower(), spice_num(im.group(2)), spice_num(im.group(3))
            cid = P.mk("cell", cur)
            did = P.mk("dev", dev)
            add_r(cid, cur, "Cell", "uses_device", did, dev, "Device", prov)
            n_edge += 1
            for val, prop, rl in ((l, "channel_length", "instantiated_at_channel_length_bin"),
                                  (w, "channel_width", "instantiated_at_channel_width_bin")):
                if val is None:
                    continue
                b = P.bin_geometry(val * 1e6, prop)   # CDL is in metres
                if b:
                    add_r(did, dev, "Device", rl, b[0], b[1], "Bin", prov)
    print(f"[ihp_sg13g2] {n_cell} standard cells, {n_edge} cell->device edges")


# ---------------------------------------------------------------------------
# G. Liberty PVT corners
# ---------------------------------------------------------------------------
_LIBFN = re.compile(
    r"^(?P<lib>.+?)_(?P<corner>fast|slow|typ)_(?P<v>\d+p\d+)V"
    r"(?:_(?P<iov>\d+p\d+)V)?_(?P<t>m?\d+)C\.lib$", re.I)
_CORNER_LIB = {"fast": "ff", "slow": "ss", "typ": "tt"}


def harvest_liberty():
    n = 0
    for path in sorted(glob.glob(os.path.join(REF, "*", "lib", "*.lib"))):
        fn = os.path.basename(path)
        m = _LIBFN.match(fn)
        if not m:
            continue
        libname = m.group("lib")
        rel = f"ihp_sg13g2:{os.path.relpath(path, ROOT)}"
        lid = P.mk("cell", libname)
        add_r(PROC_ID, PROC_TXT, "Process", "provides_cell_library",
              lid, libname, "CellLibrary", rel)
        cid, ctxt = P.corner_node(_CORNER_LIB[m.group("corner").lower()])
        add_r(lid, libname, "CellLibrary", "characterized_at_corner",
              cid, ctxt, "Class", rel)
        v = float(m.group("v").replace("p", "."))
        vc, vtxt = P.voltage_domain_class(v)
        add_r(lid, libname, "CellLibrary", "characterized_at_supply_voltage",
              vc, vtxt, "Class", rel)
        if m.group("iov"):
            iov = float(m.group("iov").replace("p", "."))
            ic, itxt = P.voltage_domain_class(iov)
            add_r(lid, libname, "CellLibrary", "characterized_at_io_voltage",
                  ic, itxt, "Class", rel)
        ts = m.group("t")
        temp = -float(ts[1:]) if ts.lower().startswith("m") else float(ts)
        tb = P.bin_temperature(temp)
        if tb:
            add_r(lid, libname, "CellLibrary", "characterized_at_temperature_bin",
                  tb[0], tb[1], "Bin", rel)
        n += 1
    print(f"[ihp_sg13g2] {n} Liberty PVT corner files")


# ---------------------------------------------------------------------------
# H. IC-CAP .mdm characterization -> reified measurement events
# ---------------------------------------------------------------------------
# directory -> the device the structure characterizes
_MEAS_DEVICE = {
    "SG13_nmosXm1Y3": "sg13_lv_nmos", "SG13_pmosXm1Y3": "sg13_lv_pmos",
    "SG13_nmosHVXm1Y3": "sg13_hv_nmos", "SG13_pmosHVXm1Y3": "sg13_hv_pmos",
}
# measured output channel -> (parameter class, text) per device family
_CHANNEL_MOS = {
    "id": ("drain_current", "drain current"), "ig": ("gate_current", "gate current"),
    "ib": ("bulk_current", "bulk current"), "is": ("source_current", "source current"),
}
_CHANNEL_BIP = {
    "ic": ("collector_current", "collector current"),
    "ib": ("base_current", "base current"),
    "ie": ("emitter_current", "emitter current"),
}
_METHOD_TEXT = {
    "dc_idvg": "DC Id-Vg sweep", "dc_idvd": "DC Id-Vd sweep",
    "fg_vce": "forward Gummel", "fo_ib": "forward output",
    "ro_vc0": "reverse output", "spar": "S-parameter measurement",
    "c_oxide": "oxide capacitance", "cbc": "base-collector capacitance",
}


def _parse_mdm(path):
    """Parse one .mdm: returns (values dict, inputs, outputs, max-abs per column).

    Only ONE scalar per output channel is retained (the maximum magnitude over
    the whole sweep) -- see the module docstring on the harvest conventions 5/6.
    """
    values, inputs, outputs = {}, [], []
    maxabs: dict[str, float] = {}
    section = None
    cols = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if s.startswith("ICCAP_INPUTS"):
                section = "in"
                continue
            if s.startswith("ICCAP_OUTPUTS"):
                section = "out"
                continue
            if s.startswith("ICCAP_VALUES"):
                section = "val"
                continue
            if s.startswith("END_HEADER"):
                section = None
                continue
            if s.startswith("BEGIN_DB"):
                section, cols = "db", None
                continue
            if s.startswith("END_DB"):
                section, cols = None, None
                continue
            if section == "in":
                parts = s.split()
                if parts:
                    inputs.append(parts[0])
            elif section == "out":
                parts = s.split()
                if parts:
                    outputs.append(parts[0])
            elif section == "val":
                vm = re.match(r'^(\S+)\s+"(.*)"\s*$', s)
                if vm:
                    values[vm.group(1)] = vm.group(2).strip()
            elif section == "db":
                if s.startswith("#"):
                    cols = s[1:].split()
                    continue
                if s.startswith("ICCAP_VAR") or cols is None:
                    continue
                parts = s.split()
                if len(parts) != len(cols):
                    continue
                for name, tok in zip(cols, parts):
                    try:
                        v = abs(float(tok))
                    except ValueError:
                        continue
                    if v > maxabs.get(name, 0.0):
                        maxabs[name] = v
    return values, inputs, outputs, maxabs


def harvest_mdm():
    paths = sorted(glob.glob(os.path.join(MEAS, "**", "*.mdm"), recursive=True))
    n = 0
    for path in paths:
        rel = os.path.relpath(path, ROOT)
        fn = os.path.basename(path)
        parent = os.path.basename(os.path.dirname(path))

        # which device does this test structure characterize?
        dev = _MEAS_DEVICE.get(parent)
        if dev is None:
            pm = re.match(r"^(npn13g2[lv]?)_T\d+$", parent, re.I)
            if pm:
                dev = pm.group(1).lower()
            elif parent == "pnpMPA":
                dev = "pnpmpa"
        if dev is None:
            continue          # doc/test-structure dirs -- nothing to attach to

        try:
            values, inputs, outputs, maxabs = _parse_mdm(path)
        except OSError:
            continue

        # method: MOS filenames are dev~DUT~setup~temp; HBT filenames are setup
        method = None
        parts = fn[:-4].split("~")
        if len(parts) == 4:
            method = parts[2]
        else:
            method = re.sub(r"_(RF|deemb)$", "", fn[:-4], flags=re.I)
            method = re.sub(r"_D\d+$", "", method)
            method = re.sub(r"_[a-z]\d{4}_DUT\d+$", "", method, flags=re.I)
        method_key = P.norm_id(method)[:40]
        if not method_key:
            continue

        mid = P.mk("meas", f"sg13g2_{parent}_{os.path.splitext(fn)[0]}")
        mtxt = f"{method} on {dev} ({parent})"
        prov = f"ihp_sg13g2:{rel}"
        dev_id = P.mk("dev", dev)

        add_r(dev_id, dev, "Device", "has_measurement", mid, mtxt,
              "Measurement", prov)
        add_r(mid, mtxt, "Measurement", "used_method", f"class:{method_key}",
              _METHOD_TEXT.get(method_key, method.replace("_", " ")), "Class", prov)

        # temperature: the header TEMP is degrees Celsius and is authoritative
        # (the filename's "300K" is only a nominal label)
        temp = spice_num(values.get("TEMP", ""))
        if temp is not None:
            tb = P.bin_temperature(temp)
            if tb:
                add_r(mid, mtxt, "Measurement", "at_temperature_bin",
                      tb[0], tb[1], "Bin", prov)

        # device geometry under test
        for key, prop, rl in (("MAIN.L", "channel_length", "measured_at_channel_length_bin"),
                              ("MAIN.W", "channel_width", "measured_at_channel_width_bin")):
            v = spice_num(values.get(key, ""))
            if v is None:
                continue
            b = P.bin_geometry(v * 1e6, prop)
            if b:
                add_r(mid, mtxt, "Measurement", rl, b[0], b[1], "Bin", prov)
        for key, prop, rl in (("DEV_GEOM_L", "emitter_length", "measured_at_emitter_length_bin"),
                              ("DEV_GEOM_W", "emitter_width", "measured_at_emitter_width_bin")):
            v = spice_num(values.get(key, ""))
            if v is None:
                continue
            b = P.bin_geometry(v, prop)      # already micrometres
            if b:
                add_r(mid, mtxt, "Measurement", rl, b[0], b[1], "Bin", prov)

        # silicon provenance: technology, lot, module
        techno = values.get("TECHNO", "").strip()
        if techno:
            add_r(mid, mtxt, "Measurement", "measured_on_technology",
                  f"class:{P.norm_id(techno)}", techno, "Class", prov)
        lot = values.get("LOT", "").strip()
        if lot:
            wafer = values.get("WAFER", "").strip()
            sid = P.mk("samp", f"lot_{lot}" + (f"_w{wafer}" if wafer else ""))
            stxt = f"lot {lot}" + (f" wafer {wafer}" if wafer else "")
            add_r(mid, mtxt, "Measurement", "measured_on_sample", sid, stxt,
                  "Sample", prov)
        module = values.get("MODULE", "").strip()
        if module:
            add_r(mid, mtxt, "Measurement", "measured_on_test_structure",
                  P.mk("samp", f"module_{module}"), module, "Sample", prov)

        # swept bias variables
        for v in inputs:
            vk = P.norm_id(v)
            if vk:
                add_r(mid, mtxt, "Measurement", "sweeps_variable",
                      f"class:{vk}", v, "Class", prov)

        # one sub-event per measured output channel, holding a single scalar
        # summary (max magnitude over the sweep). No per-point triples.
        chmap = _CHANNEL_BIP if dev.startswith(("npn", "pnp")) else _CHANNEL_MOS
        for out in outputs:
            ok = out.lower()
            if ok not in chmap or ok not in maxabs:
                continue
            cls, ctxt = chmap[ok]
            cid = P.mk("meas", f"sg13g2_{parent}_{os.path.splitext(fn)[0]}_{ok}")
            ctxt_full = f"{ctxt} channel of {mtxt}"
            add_r(mid, mtxt, "Measurement", "has_output_channel", cid,
                  ctxt_full, "Measurement", prov)
            add_r(cid, ctxt_full, "Measurement", "characterizes_parameter",
                  f"class:{cls}", ctxt, "Class", prov)
            b = P.bin_decade(cls, maxabs[ok], "A")
            if b:
                add_r(cid, ctxt_full, "Measurement", "has_max_magnitude_bin",
                      b[0], b[1], "Bin", prov)
        n += 1
    print(f"[ihp_sg13g2] {n} .mdm characterization files reified "
          f"(of {len(paths)} found)")


def main():
    harvest_devices()
    harvest_models()
    harvest_corners()
    harvest_rules()
    harvest_tech_lef()
    harvest_cells()
    harvest_liberty()
    harvest_mdm()

    df = triples_to_frame(T)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    stats = write_processed(df, OUT)
    print(f"[ihp_sg13g2] {stats}")
    print(f"[ihp_sg13g2] relations: {sorted(df.relation_id.unique())}")


if __name__ == "__main__":
    main()
