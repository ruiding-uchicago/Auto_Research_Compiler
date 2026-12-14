"""Harvest the GlobalFoundries GF180MCU open PDK into the unified KG schema.

Source repositories (all Apache-2.0, shallow-cloned into ``data/raw/pdk/``)
---------------------------------------------------------------------------
    git clone --depth 1 https://github.com/google/gf180mcu-pdk.git gf180mcu-pdk
    git clone --depth 1 https://github.com/google/globalfoundries-pdk-libs-gf180mcu_fd_pr.git gf180_fd_pr
    git clone --depth 1 https://github.com/google/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0.git gf180_sc7t

License (verified by reading the files, not assumed)
----------------------------------------------------
``gf180mcu-pdk/LICENSE`` is the verbatim Apache License 2.0, and the README
states: "The GF180MCU PDK is released under the Apache 2.0 license".  The
*data* files carry the same grant in-band -- every CDL netlist and model card
begins with "Copyright 2022 GlobalFoundries PDK Authors / Licensed under the
Apache License, Version 2.0".  Apache-2.0 is on the the harvest conventions permitted list
and covers derived works, so redistribution of this KG is permitted.

What is extracted, and from which files
---------------------------------------
A. ``docs/physical_verification/design_manual/tables_clear/69_Device_List_184.csv``
   The authoritative GF180MCU device catalog (~109 devices).  Gives device
   name, compact-model name, device category (section rows), the nominal
   voltage domain (from the description text and the ``_03v3``-style name
   token), and the DNWELL isolation context.
B. ``docs/analog/model_parameters/{LV,HV}/tables_clear/`` model tables
   (MOSFETs / Diodes / BJTs / Resistors / MOSCAP / MIM).  Gives each model's
   formulation (BSIM4 vs subcircuit) and whether corner / global-statistical /
   local-statistical variants exist.
C. ``.../tables_clear/18_Corner.csv`` (LV) and ``4_Corner.csv`` (HV), plus the
   ``.lib <name>_t|_f|_s|_fs|_sf|_stat`` section headers in the real model deck
   ``gf180_fd_pr/models/ngspice/sm141064.ngspice``.  Gives model->corner edges.
D. 85 design-rule tables in ``docs/physical_verification/design_manual/tables_clear/``.
   Gives layer nodes, design-rule nodes, the numeric rule value (binned), the
   rule predicate (min width / spacing / enclosure / area), and -- for the
   voltage-binned tables -- which voltage domain each rule applies in.
E. 27 electrical-spec tables in ``docs/analog/spice/elec_specs/tables_clear/``.
   Min/typ/max device parameter specs -> reified measurement events.
F. ``docs/analog/layout/inter_specs/tables_clear/5_Sheet_Rho_table.csv``.
   Per-metal-layer sheet resistance.
G. ``gf180_sc7t/cells/*/*.cdl`` standard-cell netlists -> cell uses_device
   edges with channel-length bins; ``gf180_sc7t/cells/*/*__<corner>_<T>_<V>.lib``
   filenames -> cell characterization corner / temperature / supply voltage.

Binning (the harvest conventions 3)
------------------------
All bin edges are *physically meaningful* semiconductor ranges, never
quantiles -- see ``parsers/pdk_common.py``.  Lithographic dimensions use
decade-ish edges (0.1/0.2/0.5/1/3/10 um); voltages use the standard CMOS
domain families; temperatures use the standard characterization points;
electrical specs use signed decades tagged with parameter and unit.

Reification (the harvest conventions 4)
----------------------------
Every electrical specification is a ``meas:`` node carrying
``characterizes_parameter`` plus separate min/typ/max value bins, so no
condition is ever baked into a relation id.

Not a trajectory dataset, so the harvest conventions 5 does not apply.

New entity prefixes beyond the spec's list (reported): ``model:`` compact
model, ``layer:`` mask layer, ``rule:`` design rule, ``cell:`` standard cell.

Run:
    python -m data_pipeline.harvest_gf180mcu
"""
from __future__ import annotations

import csv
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
RAW = os.path.join(DATA_ROOT, "raw", "pdk")
OUT = os.path.join(DATA_ROOT, "processed", "gf180mcu")

DOCS = os.path.join(RAW, "gf180mcu-pdk", "docs")
DRC_DIR = os.path.join(DOCS, "physical_verification", "design_manual", "tables_clear")
MP_LV = os.path.join(DOCS, "analog", "model_parameters", "LV", "tables_clear")
MP_HV = os.path.join(DOCS, "analog", "model_parameters", "HV", "tables_clear")
ELEC = os.path.join(DOCS, "analog", "spice", "elec_specs", "tables_clear")
INTER = os.path.join(DOCS, "analog", "layout", "inter_specs", "tables_clear")
NGSPICE = os.path.join(RAW, "gf180_fd_pr", "models", "ngspice", "sm141064.ngspice")
SC_CELLS = os.path.join(RAW, "gf180_sc7t", "cells")

KG = "gf180mcu"
PROC_ID, PROC_TXT = "proc:gf180mcu", "GF180MCU 180nm process"

T: list[Triple] = []


def add(h, r, t, ht, rt, tt, hty, tty, prov, dom=KG):
    T.append(Triple(h, r, t, ht, rt, tt, hty, tty, dom, prov))


def rel_text(rid: str) -> str:
    return rid.replace("_", " ")


def add_r(h, hid_txt, hty, rid, t, tid_txt, tty, prov, dom=KG):
    """Convenience: emit one triple, deriving relation_text from relation_id."""
    add(h, rid, t, hid_txt, rel_text(rid), tid_txt, hty, tty, prov, dom)


def read_csv(path):
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        return [row for row in csv.reader(f)]


def num(s):
    """Parse a bare number out of a design-rule / spec cell, else None."""
    if s is None:
        return None
    s = str(s).strip().replace("−", "-").replace("−", "-")
    s = s.replace("μ", "u").replace("µ", "u")
    if s in ("", "-", "--", "\\-", "NA", "N/A", "na", "TBD", "None"):
        return None
    m = re.match(r"^[<>~=]?\s*([+-]?\d+(?:\.\d+)?)", s)
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# A. device catalog
# ---------------------------------------------------------------------------
_CAT_TEXT = {
    "mosfet": "MOSFET", "bjt": "bipolar junction transistor", "diode": "diode",
    "resistor": "resistor", "capacitor_mim": "MIM capacitor",
    "capacitor_mos": "MOS capacitor", "esd_sab_mosfet": "ESD SAB MOSFET",
    "efuse": "eFuse",
}

devices: dict[str, str] = {}          # device name -> model name
dev_voltage: dict[str, float] = {}
model_category: dict[str, str] = {}   # model name -> device-category key


def harvest_devices():
    path = os.path.join(DRC_DIR, "69_Device_List_184.csv")
    rows = read_csv(path)
    prov_base = "gf180mcu:69_Device_List_184.csv"
    category = None
    for i, row in enumerate(rows):
        if len(row) < 4:
            continue
        c0, dev, model, desc = (row[0].strip(), row[1].strip(),
                                row[2].strip(), row[3].strip())
        # section row: category in col0, everything else empty
        if c0 and not dev and not model:
            if c0.upper().startswith("NO."):
                continue
            category = c0
            continue
        if not dev or dev.lower() == "device name":
            continue
        prov = f"{prov_base}#{i}"
        dev_id = P.mk("dev", dev)
        devices[dev] = model

        add_r(PROC_ID, PROC_TXT, "Process", "provides_device",
              dev_id, dev, "Device", prov)

        cat_key = None
        if category:
            cat_key = P.norm_id(category.replace("(", "").replace(")", ""))
            cid = f"class:{cat_key}"
            add_r(dev_id, dev, "Device", "has_device_category",
                  cid, _CAT_TEXT.get(cat_key, category), "Class", prov)
            if model:
                model_category.setdefault(model, cat_key)

        # compact model (device name and model name genuinely differ:
        # nfet_05v0 and nfet_06v0 both map to model nfet_06v0)
        if model:
            mid = P.mk("model", model)
            add_r(dev_id, dev, "Device", "has_compact_model",
                  mid, model, "Model", prov)

        # voltage domain: prefer the explicit "3.3V ..." in the description,
        # fall back to the _03v3 name token. The two agree where both exist.
        v = None
        m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*V\b", desc, re.I)
        if m:
            v = float(m.group(1))
        else:
            v = P.nominal_voltage(dev)
        if v is not None:
            dev_voltage[dev] = v
            cid, ctxt = P.voltage_domain_class(v)
            add_r(dev_id, dev, "Device", "implemented_in_voltage_domain",
                  cid, ctxt, "Class", prov)
            b = P.bin_voltage(v)
            if b:
                add_r(dev_id, dev, "Device", "has_voltage_rating_bin",
                      b[0], b[1], "Bin", prov)

        # DNWELL isolation context
        dl = desc.lower()
        if "inside dnwell" in dl or "inside dwenll" in dl:
            add_r(dev_id, dev, "Device", "located_in_well_context",
                  "class:inside_dnwell", "inside deep n-well", "Class", prov)
        elif "outside dnwell" in dl:
            add_r(dev_id, dev, "Device", "located_in_well_context",
                  "class:outside_dnwell", "outside deep n-well", "Class", prov)


# ---------------------------------------------------------------------------
# B. model formulation + corner/statistical availability
# ---------------------------------------------------------------------------
_MODEL_TABLES = [
    (MP_LV, "03_MOSFETs.csv"), (MP_LV, "04_Diodes.csv"), (MP_LV, "05_BJTs.csv"),
    (MP_LV, "06_Resistors.csv"), (MP_LV, "07_MOSCAP.csv"), (MP_LV, "08_MIM.csv"),
    (MP_HV, "1_MOSFETs.csv"),
]


def harvest_models():
    for d, fn in _MODEL_TABLES:
        path = os.path.join(d, fn)
        if not os.path.exists(path):
            continue
        rows = read_csv(path)
        if not rows:
            continue
        prov_base = f"gf180mcu:{fn}"
        for i, row in enumerate(rows[1:], start=1):
            if len(row) < 2 or not row[0].strip():
                continue
            model, desc = row[0].strip(), row[1].strip()
            if model.lower().startswith("model name"):
                continue
            prov = f"{prov_base}#{i}"
            mid = P.mk("model", model)

            # formulation: "BSIM4 model for 0.18um 3.3V NMOS" / "Subcircuit model..."
            fm = re.search(r"\b(BSIM4|BSIM3|Subcircuit|Diode|VBIC|Gummel[- ]Poon)\b",
                           desc, re.I)
            if fm:
                f_key = P.norm_id(fm.group(1))
                add_r(mid, model, "Model", "has_model_formulation",
                      f"class:{f_key}", fm.group(1), "Class", prov)

            # nominal voltage stated inside the model description
            vm = re.search(r"(\d+(?:\.\d+)?)\s*V\b", desc)
            if vm:
                v = float(vm.group(1))
                cid, ctxt = P.voltage_domain_class(v)
                add_r(mid, model, "Model", "modeled_in_voltage_domain",
                      cid, ctxt, "Class", prov)

            # Y/N flags for corner + statistical model availability
            hdr = [h.replace("\n", " ").strip().lower() for h in rows[0]]
            for j, cell in enumerate(row[2:], start=2):
                if j >= len(hdr):
                    break
                flag = cell.strip().upper()
                if flag != "Y":
                    continue
                col = hdr[j]
                if "corner" in col:
                    add_r(mid, model, "Model", "supports_model_mode",
                          "class:corner_model", "corner model", "Class", prov)
                elif "global" in col:
                    add_r(mid, model, "Model", "supports_model_mode",
                          "class:global_statistical", "global statistical model",
                          "Class", prov)
                elif "local" in col:
                    add_r(mid, model, "Model", "supports_model_mode",
                          "class:local_statistical", "local statistical model",
                          "Class", prov)
                elif "scalable" in col:
                    add_r(mid, model, "Model", "supports_model_mode",
                          "class:scalable_model", "geometry-scalable model",
                          "Class", prov)


# ---------------------------------------------------------------------------
# C. corners, from the real ngspice deck's .lib section names
# ---------------------------------------------------------------------------
_CORNER_SUFFIX = {
    "t": "tt", "f": "ff", "s": "ss", "fs": "fs", "sf": "sf",
    "typical": "tt", "ff": "ff", "ss": "ss",
    "stat": "stat", "mc": "mc", "mm": "mismatch", "statistical": "stat",
}

# The ngspice deck names its model families differently from the design
# manual's device table: the deck says "nmos_3p3", the device list says the
# model is "nfet_03v3".  They are the same model, so alias the deck names onto
# the device-table names -- otherwise the corner / model-card subgraph is a
# disconnected component with no edge to any device.
_MOS_FAMILY_ALIAS = {
    "nmos_3p3": "nfet_03v3", "pmos_3p3": "pfet_03v3",
    "nmos_6p0": "nfet_06v0", "pmos_6p0": "pfet_06v0",
    "nmos_6p0_nat": "nfet_06v0_nvt",
}
# Generic deck sections ("bjt_mc", "res_typical") apply to a whole device
# class rather than one model, so they expand to every model of that category.
_GROUP_CATEGORY = {
    "bjt": "bjt", "res": "resistor", "diode": "diode",
    "moscap": "capacitor_mos", "mimcap": "capacitor_mim", "fets": "mosfet",
}


def _models_for_family(family: str) -> list[str]:
    if family in _MOS_FAMILY_ALIAS:
        return [_MOS_FAMILY_ALIAS[family]]
    cat = _GROUP_CATEGORY.get(family)
    if cat:
        return sorted(m for m, c in model_category.items() if c == cat)
    return []


def harvest_corners():
    if not os.path.exists(NGSPICE):
        print("[gf180mcu] WARN: ngspice deck absent, skipping corner sections")
        return
    prov = "gf180mcu:models/ngspice/sm141064.ngspice"
    seen = set()
    with open(NGSPICE, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.match(r"^\.lib\s+([a-z0-9_]+)\s*$", line.strip(), re.I)
            if not m:
                continue
            sect = m.group(1).lower()
            # split trailing corner token off the model-family name
            parts = sect.rsplit("_", 1)
            if len(parts) != 2:
                continue
            family, suf = parts
            corner = _CORNER_SUFFIX.get(suf)
            if not corner or (sect in seen):
                continue
            seen.add(sect)
            cid, ctxt = P.corner_node(corner)
            for model in _models_for_family(family):
                add_r(P.mk("model", model), model, "Model", "valid_at_corner",
                      cid, ctxt, "Class", prov)

    # corner definitions (human descriptions) from the two Corner.csv tables
    for d, fn in [(MP_LV, "18_Corner.csv"), (MP_HV, "4_Corner.csv")]:
        path = os.path.join(d, fn)
        if not os.path.exists(path):
            continue
        for i, row in enumerate(read_csv(path)[1:], start=1):
            if len(row) < 2 or not row[0].strip():
                continue
            name = P.norm_id(row[0])
            if name in ("corner", "corner_library_name"):
                continue
            cid, ctxt = P.corner_node(name)
            add_r(PROC_ID, PROC_TXT, "Process", "defines_corner", cid, ctxt,
                  "Class", f"gf180mcu:{fn}#{i}")


# ---------------------------------------------------------------------------
# C2. BSIM4 model cards in the real ngspice deck.
#
# Each card is a geometry BIN of a model family:
#     .model nmos_3p3.0 nmos
#     + level = 54  lmin = 2.8e-007  lmax = 5e-007  wmin = ...  vth0 = 0.708
# We keep the family -> bin hierarchy (rather than flattening to
# "device has vth0 = 0.708") and reify each extracted parameter value.
# ---------------------------------------------------------------------------
_MODEL_HDR = re.compile(r"^\.model\s+(\S+?)\.(\d+)\s+(\S+)", re.I)
_PARAM = re.compile(r"^\+\s*([a-z0-9_]+)\s*=\s*([-\deE.+]+)", re.I)
_LEVEL_CLASS = {
    "54": ("class:bsim4", "BSIM4"), "49": ("class:bsim3", "BSIM3"),
    "8": ("class:bsim3", "BSIM3"), "1": ("class:mos_level1", "MOS level 1"),
    "3": ("class:mos_level3", "MOS level 3"), "9": ("class:vbic", "VBIC"),
}
# parameter -> (class node, unit, scale to that unit)
_CARD_PARAMS = {
    "vth0": ("threshold_voltage", "V", 1.0),
    "toxe": ("gate_oxide_thickness", "nm", 1e9),
    "u0": ("low_field_mobility", "m2/Vs", 1.0),
    "rsh": ("sheet_resistance", "ohm/sq", 1.0),
    "nch": ("channel_doping", "cm-3", 1.0),
}


def harvest_model_cards():
    if not os.path.exists(NGSPICE):
        return
    prov_base = "gf180mcu:models/ngspice/sm141064.ngspice"
    n = 0
    cur = None          # (family, binidx, dict of params)
    cards = []
    with open(NGSPICE, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = _MODEL_HDR.match(line.strip())
            if m:
                if cur:
                    cards.append(cur)
                cur = [m.group(1).lower(), m.group(2), m.group(3).lower(), {}]
                continue
            if cur is None:
                continue
            pm = _PARAM.match(line.strip())
            if pm:
                try:
                    cur[3][pm.group(1).lower()] = float(pm.group(2))
                except ValueError:
                    pass
            elif line.strip() and not line.strip().startswith(("+", "*")):
                cards.append(cur)
                cur = None
    if cur:
        cards.append(cur)

    for family, bidx, dtype, params in cards:
        prov = f"{prov_base}#{family}.{bidx}"
        # same deck-name -> device-table-name aliasing as the corner sections
        family = _MOS_FAMILY_ALIAS.get(family, family)
        fam_id = P.mk("model", family)
        bin_id = P.mk("model", f"{family}.{bidx}")
        bin_txt = f"{family} bin {bidx}"
        add_r(fam_id, family, "Model", "has_model_bin", bin_id, bin_txt,
              "Model", prov)

        lvl = params.get("level")
        if lvl is not None:
            key = str(int(lvl))
            if key in _LEVEL_CLASS:
                cid, ctxt = _LEVEL_CLASS[key]
                add_r(fam_id, family, "Model", "has_model_formulation",
                      cid, ctxt, "Class", prov)

        # geometry validity range of this bin (SPICE stores metres)
        for lo_k, prop, rel in (("lmin", "channel_length", "valid_for_channel_length_bin"),
                                ("wmin", "channel_width", "valid_for_channel_width_bin")):
            v = params.get(lo_k)
            if v is None:
                continue
            b = P.bin_geometry(v * 1e6, prop)
            if b:
                add_r(bin_id, bin_txt, "Model", rel, b[0], b[1], "Bin", prov)

        tnom = params.get("tnom")
        if tnom is not None:
            tb = P.bin_temperature(tnom)
            if tb:
                add_r(bin_id, bin_txt, "Model", "extracted_at_temperature_bin",
                      tb[0], tb[1], "Bin", prov)

        for pk, (cls, unit, scale) in _CARD_PARAMS.items():
            v = params.get(pk)
            if v is None:
                continue
            mid = P.mk("meas", f"gf180_card_{family}_{bidx}_{pk}")
            mtxt = f"{pk} of {family} bin {bidx}"
            add_r(bin_id, bin_txt, "Model", "has_model_parameter",
                  mid, mtxt, "Measurement", prov)
            add_r(mid, mtxt, "Measurement", "characterizes_parameter",
                  f"class:{cls}", cls.replace("_", " "), "Class", prov)
            b = P.bin_decade(cls, v * scale, unit)
            if b:
                add_r(mid, mtxt, "Measurement", "has_typ_value_bin",
                      b[0], b[1], "Bin", prov)
        n += 1
    print(f"[gf180mcu] parsed {n} SPICE model cards (geometry bins + parameters)")


# ---------------------------------------------------------------------------
# D. design rules
# ---------------------------------------------------------------------------
_RULE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,9}\.\d+[a-z]?\*?$")
_LAYER_ROW = re.compile(r"^\s*([A-Za-z0-9_]+)\s*(?:=|-{2,})\s*(.+)$")


def _rule_predicate(desc: str):
    d = desc.lower()
    if "area" in d and ("min" in d or "minimum" in d):
        return "min_area", "minimum area"
    if re.search(r"\b(space|spacing)\b", d):
        return ("min_spacing", "minimum spacing") if "max" not in d else ("max_spacing", "maximum spacing")
    if re.search(r"\b(overlap|enclose|enclosure|extension)\b", d):
        return "min_enclosure", "minimum enclosure"
    if re.search(r"\bwidth\b", d):
        return ("max_width", "maximum width") if d.strip().startswith("max") else ("min_width", "minimum width")
    if re.search(r"\b(size|length)\b", d):
        return "min_size", "minimum size"
    if "density" in d:
        return "density_rule", "density rule"
    if "ratio" in d:
        return "ratio_rule", "ratio rule"
    return None


def harvest_rules():
    n_files = 0
    for path in sorted(glob.glob(os.path.join(DRC_DIR, "*.csv"))):
        fn = os.path.basename(path)
        if fn.startswith("69_Device_List"):
            continue
        rows = read_csv(path)
        if len(rows) < 2:
            continue
        prov_base = f"gf180mcu:{fn}"

        # optional pseudo-header row 2: "Layer,DF = Diffusion...,3.3V,5V/6V"
        layer_id = layer_txt = None
        vcols: dict[int, float] = {}
        start = 1
        r1 = rows[1] if len(rows) > 1 else []
        if r1 and r1[0].strip().lower() == "layer":
            lm = _LAYER_ROW.match(r1[1]) if len(r1) > 1 else None
            if lm:
                layer_id = P.mk("layer", lm.group(1))
                layer_txt = lm.group(1).strip()
                add_r(PROC_ID, PROC_TXT, "Process", "defines_layer",
                      layer_id, layer_txt, "Layer", f"{prov_base}#1")
            for j, cell in enumerate(r1[2:], start=2):
                vm = re.search(r"(\d+(?:\.\d+)?)\s*V", cell)
                if vm:
                    vcols[j] = float(vm.group(1))
            start = 2

        used = False
        for i, row in enumerate(rows[start:], start=start):
            if not row or not row[0].strip():
                continue
            rno = row[0].strip()
            if not _RULE_RE.match(rno):
                continue
            desc = row[1].strip().replace("\n", " ") if len(row) > 1 else ""
            pred = _rule_predicate(desc)
            prov = f"{prov_base}#{i}"
            rid = P.mk("rule", f"gf180_{rno.rstrip('*')}")
            rtxt = f"{rno.rstrip('*')}: {desc[:120]}" if desc else rno

            # layer node: from the pseudo-header, else from the rule prefix
            lid, ltxt = layer_id, layer_txt
            if lid is None:
                pfx = rno.split(".")[0]
                lid, ltxt = P.mk("layer", pfx), pfx
                add_r(PROC_ID, PROC_TXT, "Process", "defines_layer",
                      lid, ltxt, "Layer", prov)

            add_r(lid, ltxt, "Layer", "constrained_by", rid, rtxt, "Rule", prov)
            used = True

            if pred:
                add_r(rid, rtxt, "Rule", "has_rule_type",
                      f"class:{pred[0]}", pred[1], "Class", prov)

            is_area = "um2" in desc.lower() or (pred and pred[0] == "min_area")
            for j, cell in enumerate(row[2:], start=2):
                v = num(cell)
                if v is None:
                    continue
                b = (P.bin_value("area", v, [0, 0.01, 0.1, 1, 10, float("inf")],
                                 "um2", "um2")
                     if is_area else P.bin_dimension(v))
                if b:
                    add_r(rid, rtxt, "Rule", "has_rule_value_bin",
                          b[0], b[1], "Bin", prov)
                if j in vcols:
                    cid, ctxt = P.voltage_domain_class(vcols[j])
                    add_r(rid, rtxt, "Rule", "rule_applies_in_voltage_domain",
                          cid, ctxt, "Class", prov)
        if used:
            n_files += 1
    print(f"[gf180mcu] parsed design rules from {n_files} tables")


# ---------------------------------------------------------------------------
# E. electrical specs -> reified measurement events
# ---------------------------------------------------------------------------
_PARAM_MAP = [
    (r"\bvt0\b|threshold voltage|\bvth\b", "threshold_voltage", "threshold voltage"),
    (r"\bidsat\b|saturation current", "saturation_current", "saturation current"),
    (r"\bioff\b|subthreshold current|off.state", "off_state_current", "off-state current"),
    (r"subvt slope|subthreshold slope", "subthreshold_slope", "subthreshold slope"),
    (r"\bbv|breakdown", "breakdown_voltage", "breakdown voltage"),
    (r"rsheet|sheet resistance", "sheet_resistance", "sheet resistance"),
    (r"\bgm\b|transconductance", "transconductance", "transconductance"),
    (r"junction leakage|\bileak\b", "junction_leakage", "junction leakage"),
    (r"capacitance|\bcap\b", "capacitance", "capacitance"),
    (r"punch.?through", "punchthrough_voltage", "punch-through voltage"),
    (r"\bdibl\b", "dibl", "drain-induced barrier lowering"),
    (r"contact resistance|\brc\b", "contact_resistance", "contact resistance"),
    (r"temperature coefficient|\btcr\b", "temperature_coefficient", "temperature coefficient"),
]


def _param_node(name: str):
    n = name.lower()
    for pat, key, txt in _PARAM_MAP:
        if re.search(pat, n):
            return f"class:{key}", txt
    key = P.norm_id(re.sub(r"\(.*?\)", "", name))[:60]
    if not key:
        return None
    return f"class:{key}", re.sub(r"\s+", " ", name).strip()[:120]


def harvest_elec_specs():
    n = 0
    for path in sorted(glob.glob(os.path.join(ELEC, "*.csv"))):
        fn = os.path.basename(path)
        rows = read_csv(path)
        if len(rows) < 2:
            continue
        hdr = [h.strip().upper() for h in rows[0]]

        def col(*names):
            for nm in names:
                if nm in hdr:
                    return hdr.index(nm)
            return None

        c_par, c_dev = col("PARAMETERS"), col("XTORS", "SLM_ID", "DEVICE")
        c_min, c_typ, c_max = col("MIN"), col("TYP"), col("MAX")
        c_unit, c_dim = col("UNITS", "UNIT"), col("DIMENSIONS / COMMENTS", "DIMENSIONS/COMMENTS")
        if c_par is None or c_min is None:
            continue
        prov_base = f"gf180mcu:{fn}"

        for i, row in enumerate(rows[1:], start=1):
            if len(row) <= c_min:
                continue
            pname = row[c_par].strip().replace("\n", " ")
            if not pname:
                continue
            vals = {k: num(row[c]) if c is not None and c < len(row) else None
                    for k, c in (("min", c_min), ("typ", c_typ), ("max", c_max))}
            if all(v is None for v in vals.values()):
                continue          # section header row
            pnode = _param_node(pname)
            if not pnode:
                continue
            unit = row[c_unit].strip() if c_unit is not None and c_unit < len(row) else ""
            devname = row[c_dev].strip() if c_dev is not None and c_dev < len(row) else ""
            dim = row[c_dim].strip().replace("\n", " ") if c_dim is not None and c_dim < len(row) else ""

            prov = f"{prov_base}#{i}"
            mid = P.mk("meas", f"gf180_{os.path.splitext(fn)[0]}_{i}")
            mtxt = f"{pname} spec ({fn} row {i})"

            add_r(mid, mtxt, "Measurement", "characterizes_parameter",
                  pnode[0], pnode[1], "Class", prov)

            # subject of the spec: the transistor / SLM class named in the row
            if devname:
                dkey = P.norm_id(re.sub(r"\(.*?\)", "", devname))
                if dkey:
                    subj = P.mk("dev", dkey) if dkey in {P.norm_id(d) for d in devices} \
                        else f"class:{dkey}"
                    stype = "Device" if subj.startswith("dev:") else "Class"
                    add_r(subj, devname.strip(), stype, "has_specification",
                          mid, mtxt, "Measurement", prov)
            else:
                add_r(PROC_ID, PROC_TXT, "Process", "has_specification",
                      mid, mtxt, "Measurement", prov)

            for k, v in vals.items():
                if v is None:
                    continue
                b = P.bin_decade(pnode[0].split(":", 1)[1], v, unit)
                if b:
                    add_r(mid, mtxt, "Measurement", f"has_{k}_value_bin",
                          b[0], b[1], "Bin", prov)

            # test geometry, when the table states one (e.g. "W/L = 10/0.28")
            gm = re.search(r"W/L\s*=\s*([\d.]+)\s*/\s*([\d.]+)", dim)
            if gm:
                bl = P.bin_geometry(float(gm.group(2)), "channel_length")
                if bl:
                    add_r(mid, mtxt, "Measurement", "measured_at_channel_length_bin",
                          bl[0], bl[1], "Bin", prov)
            n += 1
    print(f"[gf180mcu] reified {n} electrical-spec measurement events")


# ---------------------------------------------------------------------------
# F. per-layer sheet resistance
# ---------------------------------------------------------------------------
def harvest_sheet_rho():
    path = os.path.join(INTER, "5_Sheet_Rho_table.csv")
    if not os.path.exists(path):
        return
    fn = os.path.basename(path)
    for i, row in enumerate(read_csv(path)[1:], start=1):
        if len(row) < 3 or not row[0].strip():
            continue
        layer = row[0].strip()
        v = num(row[2])
        if v is None:
            continue
        prov = f"gf180mcu:{fn}#{i}"
        lid = P.mk("layer", layer)
        add_r(PROC_ID, PROC_TXT, "Process", "defines_layer", lid, layer,
              "Layer", prov)
        b = P.bin_decade("sheet_resistance", v, "ohm/sq")
        if b:
            add_r(lid, layer, "Layer", "has_sheet_resistance_bin",
                  b[0], b[1], "Bin", prov)


# ---------------------------------------------------------------------------
# G. standard cells -> devices, and cell characterization corners
# ---------------------------------------------------------------------------
_MOS_LINE = re.compile(
    r"^M\S+\s+(?:\S+\s+){4}(\S+)\s+.*?W=([\deE.+-]+).*?L=([\deE.+-]+)", re.I)
_LIB_FN = re.compile(
    r"__([a-z]{2})_(n?\d+)C_(\d+)v(\d+)\.lib$", re.I)
CELL_LIB = "gf180mcu_fd_sc_mcu7t5v0"


def harvest_cells():
    if not os.path.isdir(SC_CELLS):
        print("[gf180mcu] WARN: standard-cell repo absent, skipping cells")
        return
    n_cells = n_edges = 0
    for cdl in sorted(glob.glob(os.path.join(SC_CELLS, "*", "*.cdl"))):
        fn = os.path.basename(cdl)
        cell = os.path.splitext(fn)[0]
        short = cell.split("__")[-1]
        cid = P.mk("cell", cell)
        prov = f"gf180mcu:{CELL_LIB}/{fn}"
        add_r(PROC_ID, PROC_TXT, "Process", "provides_cell", cid, short,
              "Cell", prov)
        n_cells += 1
        with open(cdl, encoding="utf-8", errors="replace") as f:
            for line in f:
                m = _MOS_LINE.match(line.strip())
                if not m:
                    continue
                dev, w, l = m.group(1), num(m.group(2)), num(m.group(3))
                # CDL geometry is in metres; the KG bins micrometres
                dev_id = P.mk("dev", dev)
                add_r(cid, short, "Cell", "uses_device", dev_id, dev,
                      "Device", prov)
                n_edges += 1
                for val, prop, rel in (
                        (l, "channel_length", "instantiated_at_channel_length_bin"),
                        (w, "channel_width", "instantiated_at_channel_width_bin")):
                    if val is None:
                        continue
                    b = P.bin_geometry(val * 1e6, prop)   # CDL is in metres
                    if b:
                        add_r(dev_id, dev, "Device", rel, b[0], b[1], "Bin", prov)

    # characterization corners from the per-cell Liberty filenames
    n_lib = 0
    for lib in sorted(glob.glob(os.path.join(SC_CELLS, "*", "*.lib"))):
        fn = os.path.basename(lib)
        m = _LIB_FN.search(fn)
        if not m:
            continue
        cell = fn.split("__")[0] + "__" + fn.split("__")[1]
        cid = P.mk("cell", cell)
        short = fn.split("__")[1]
        corner, temp_s, vi, vf = m.groups()
        prov = f"gf180mcu:{CELL_LIB}/{fn}"
        cn, ctxt = P.corner_node(corner.lower())
        add_r(cid, short, "Cell", "characterized_at_corner", cn, ctxt,
              "Class", prov)
        temp = -float(temp_s[1:]) if temp_s.lower().startswith("n") else float(temp_s)
        tb = P.bin_temperature(temp)
        if tb:
            add_r(cid, short, "Cell", "characterized_at_temperature_bin",
                  tb[0], tb[1], "Bin", prov)
        v = float(f"{vi}.{vf}")
        vc, vtxt = P.voltage_domain_class(v)
        add_r(cid, short, "Cell", "characterized_at_supply_voltage",
              vc, vtxt, "Class", prov)
        n_lib += 1
    print(f"[gf180mcu] {n_cells} cell netlists, {n_edges} cell->device edges, "
          f"{n_lib} Liberty corner files")


def main():
    harvest_devices()
    harvest_models()
    harvest_corners()
    harvest_model_cards()
    harvest_rules()
    harvest_elec_specs()
    harvest_sheet_rho()
    harvest_cells()

    df = triples_to_frame(T)
    # drop degenerate self-loops rather than shipping them
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    stats = write_processed(df, OUT)
    print(f"[gf180mcu] {stats}")
    print(f"[gf180mcu] relations: {sorted(df.relation_id.unique())}")


if __name__ == "__main__":
    main()
