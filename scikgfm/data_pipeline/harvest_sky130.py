"""Harvest the SkyWater SKY130 open PDK (primitive devices) into the KG schema.

Source repository (Apache-2.0, shallow-cloned into ``data/raw/pdk/``)
-----------------------------------------------------------------------
    git clone --depth 1 https://github.com/google/skywater-pdk-libs-sky130_fd_pr.git sky130_fd_pr

License (verified by reading the files, not assumed)
----------------------------------------------------
``sky130_fd_pr/LICENSE`` is the verbatim Apache License 2.0.  The grant is
in-band in the *data* files themselves -- 1326 files in the repository, every
SPICE model card among them, open with:

    * Copyright 2020 The SkyWater PDK Authors
    * Licensed under the Apache License, Version 2.0 (the "License");

so the model cards and technology data, not merely the tooling, are
Apache-2.0.  Apache-2.0 is on the the harvest conventions permitted list.

What is extracted, and from which files
---------------------------------------
A. ``cells/<device>/`` -- 125 primitive-device directories are the device
   catalog.  The device family, threshold-voltage flavor (lvt/hvt/mvt/nvt/zvt),
   isolation variant and RF/ESD role are decoded from the directory name, and
   the SKY130 name grammar encodes the voltage rating:
   ``01v8`` = 1.8 V, ``g5v0d10v5`` = 5.0 V gate / 10.5 V drain.
B. ``models/all.spice`` -- the only voltage *grouping* in the whole PDK, a
   3-way lv / lvhvt / hv partition via the ``__dlc_rotweak`` alias.
C. ``models/sky130.lib.spice`` -- ``.lib <corner> ... .endl`` sections listing
   which device corner deck each corner pulls in.  Gives model->corner edges
   for corners tt, ff, ss, sf, fs (plus the R+C extremes ll/hh/hl/lh).
D. ``cells/<dev>/sky130_fd_pr__<dev>.bins.csv`` -- the real W/L geometry bin
   table for each binned device.
E. ``cells/<dev>/sky130_fd_pr__<dev>__tt.pm3.spice`` -- BSIM4 (level 54)
   model cards, one per geometry bin, carrying vth0 / toxe / u0 / rsh / tnom.
F. ``tech/sky130_fd_pr.tlef`` -- the single technology LEF: 14 layer
   definitions with MINWIDTH / SPACING / AREA / PITCH / THICKNESS /
   RESISTANCE RPERSQ, i.e. the numeric design rules.
G. ``cells/<dev>/tests/*_results.json`` -- regression baselines, each a real
   measured scalar (Vth for FETs, resistance for resistors, capacitance for
   caps), typed by the sibling testbench ``*__<type>.spice``.

Binning (the harvest conventions 3)
------------------------
Physically meaningful edges, never quantiles -- see ``parsers/pdk_common.py``.
Lithographic dimensions use decade-ish edges (0.1/0.2/0.5/1/3/10 um);
voltages the standard CMOS domain families; measured electrical baselines
signed decades tagged with parameter and unit.

Reification (the harvest conventions 4)
----------------------------
Every regression baseline and every extracted model-card parameter is a
``meas:`` node with ``characterizes_parameter`` / ``used_method`` /
``has_value_bin`` edges, so the measurement method is never baked into a
relation id.

Not a trajectory dataset, so the harvest conventions 5 does not apply.

Skipped, and why
----------------
* ``cells/*/tests/*__iv.data`` (256 files of simulated I-V sweep points) --
  these are continuous curves, i.e. exactly the "pure time series / swept
  curve" case the harvest conventions 6 says not to triple-ify.  Only the scalar
  extracted from each sweep (the JSON baseline) is kept.
* ``*.gds`` and ``*.magic.lef`` cell abstracts -- geometry rectangles, no
  relational content beyond the layer names already captured from the tech LEF.
* ``*.netlist.tsv`` / ``*.cdl`` are the same fixed-geometry instances in two
  encodings; the geometry they carry is already in ``bins.csv``.

New entity prefixes beyond the spec's list (reported): ``model:``, ``layer:``,
``rule:``.

Run:
    python -m data_pipeline.harvest_sky130
"""
from __future__ import annotations

import csv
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
ROOT = os.path.join(DATA_ROOT, "raw", "pdk", "sky130_fd_pr")
OUT = os.path.join(DATA_ROOT, "processed", "sky130")

CELLS = os.path.join(ROOT, "cells")
MODELS = os.path.join(ROOT, "models")
TLEF = os.path.join(ROOT, "tech", "sky130_fd_pr.tlef")

KG = "sky130"
PROC_ID, PROC_TXT = "proc:sky130", "SkyWater SKY130 130nm process"
NS = "sky130_fd_pr__"

T: list[Triple] = []


def add_r(h, htxt, hty, rid, t, ttxt, tty, prov):
    T.append(Triple(h, rid, t, htxt, rid.replace("_", " "), ttxt, hty, tty,
                    KG, prov))


def num(s):
    try:
        return float(str(s).strip())
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# A. device catalog, decoded from the cells/ directory names
# ---------------------------------------------------------------------------
_FAMILY = [
    (r"^(?:rf_|esd_|esd_rf_|special_)*nfet", "nfet", "n-channel FET"),
    (r"^(?:rf_|esd_|esd_rf_|special_)*pfet", "pfet", "p-channel FET"),
    (r"diode", "diode", "diode"),
    (r"^(?:rf_)?npn", "npn_bjt", "NPN bipolar transistor"),
    (r"^(?:rf_)?pnp", "pnp_bjt", "PNP bipolar transistor"),
    (r"^res_", "resistor", "resistor"),
    (r"^cap_var", "varactor", "varactor"),
    (r"^cap_mim", "mim_capacitor", "MIM capacitor"),
    (r"^cap_vpp", "vpp_capacitor", "vertical parallel-plate capacitor"),
    (r"^ind_|coil", "inductor", "inductor"),
    (r"nwdiode", "diode", "diode"),
]
_VT = {"lvt": "low-Vt", "hvt": "high-Vt", "mvt": "medium-Vt",
       "nvt": "native-Vt", "zvt": "zero-Vt"}
_ISO = {"iso": "isolated", "reverse_iso": "reverse-isolated",
        "withptap": "with p-tap", "noptap_iso": "isolated without p-tap"}
_GD = re.compile(r"g(\d)v(\d)d(\d{1,2})v(\d)")

devices: list[str] = []


def harvest_devices():
    for d in sorted(os.listdir(CELLS)):
        if not os.path.isdir(os.path.join(CELLS, d)):
            continue
        if d.startswith("rf_aura"):
            continue          # DRC/LVS flag pseudo-cells, not devices
        devices.append(d)
        dev_id = P.mk("dev", d)
        prov = f"sky130:cells/{d}"
        add_r(PROC_ID, PROC_TXT, "Process", "provides_device", dev_id, d,
              "Device", prov)

        for pat, key, txt in _FAMILY:
            if re.search(pat, d):
                add_r(dev_id, d, "Device", "has_device_category",
                      f"class:{key}", txt, "Class", prov)
                break

        if d.startswith("rf_") or "_rf_" in d:
            add_r(dev_id, d, "Device", "has_device_role",
                  "class:rf_device", "RF-characterized device", "Class", prov)
        if d.startswith("esd_") or "_esd" in d:
            add_r(dev_id, d, "Device", "has_device_role",
                  "class:esd_device", "ESD protection device", "Class", prov)
        if d.startswith("special_"):
            add_r(dev_id, d, "Device", "has_device_role",
                  "class:special_device", "special-purpose device", "Class", prov)

        for suf, txt in _VT.items():
            if re.search(rf"_{suf}(?:_|$)", d):
                add_r(dev_id, d, "Device", "has_threshold_voltage_flavor",
                      f"class:{suf}", txt, "Class", prov)
        for suf, txt in sorted(_ISO.items(), key=lambda kv: -len(kv[0])):
            if re.search(rf"_{suf}(?:_|$)", d):
                add_r(dev_id, d, "Device", "has_isolation_variant",
                      f"class:{suf}", txt, "Class", prov)
                break

        # voltage rating. cap_vpp names use 'p' as a MICROMETRE decimal point
        # (04p4x04p6 = 4.4x4.6 um), so they must not be read as volts.
        gd = _GD.search(d)
        if gd:
            vg = float(f"{gd.group(1)}.{gd.group(2)}")
            vd = float(f"{gd.group(3)}.{gd.group(4)}")
            for v, rel, lbl in ((vg, "implemented_in_voltage_domain", "gate"),
                                (vd, "has_drain_voltage_rating", "drain")):
                cid, ctxt = P.voltage_domain_class(v)
                add_r(dev_id, d, "Device", rel, cid, ctxt, "Class", prov)
            b = P.bin_voltage(vd)
            if b:
                add_r(dev_id, d, "Device", "has_voltage_rating_bin",
                      b[0], b[1], "Bin", prov)
        else:
            v = P.nominal_voltage(d)
            if v is not None:
                cid, ctxt = P.voltage_domain_class(v)
                add_r(dev_id, d, "Device", "implemented_in_voltage_domain",
                      cid, ctxt, "Class", prov)
                b = P.bin_voltage(v)
                if b:
                    add_r(dev_id, d, "Device", "has_voltage_rating_bin",
                          b[0], b[1], "Bin", prov)

        # every device dir with model cards has a compact model of the same name
        if glob.glob(os.path.join(CELLS, d, "*.model.spice")) or \
           glob.glob(os.path.join(CELLS, d, "*.pm3.spice")):
            add_r(dev_id, d, "Device", "has_compact_model",
                  P.mk("model", NS + d), NS + d, "Model", prov)


# ---------------------------------------------------------------------------
# B. lv / lvhvt / hv voltage-class partition from models/all.spice
# ---------------------------------------------------------------------------
_ROTWEAK = re.compile(
    rf"\+\s*{re.escape(NS)}(\S+?)__dlc_rotweak\s*=\s*(lv|lvhvt|hv)_dlc_rotweak")
_VCLASS = {"lv": ("class:low_voltage_device", "low-voltage device"),
           "lvhvt": ("class:low_voltage_high_vt_device",
                     "low-voltage high-Vt device"),
           "hv": ("class:high_voltage_device", "high-voltage device")}


def harvest_voltage_classes():
    path = os.path.join(MODELS, "all.spice")
    if not os.path.exists(path):
        return
    prov = "sky130:models/all.spice"
    n = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = _ROTWEAK.search(line)
            if not m:
                continue
            dev, cls = m.group(1), m.group(2)
            cid, ctxt = _VCLASS[cls]
            add_r(P.mk("dev", dev), dev, "Device", "belongs_to_voltage_class",
                  cid, ctxt, "Class", prov)
            n += 1
    print(f"[sky130] {n} device voltage-class assignments from all.spice")


# ---------------------------------------------------------------------------
# C. corners from models/sky130.lib.spice
# ---------------------------------------------------------------------------
_LIB_OPEN = re.compile(r"^\.lib\s+(\w+)\s*$", re.I)
_LIB_END = re.compile(r"^\.endl", re.I)
_INC = re.compile(r'^\.include\s+"\.\./cells/([^/]+)/([^"]+)"')


def harvest_corners():
    path = os.path.join(MODELS, "sky130.lib.spice")
    if not os.path.exists(path):
        return
    prov = "sky130:models/sky130.lib.spice"
    cur = None
    n = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            m = _LIB_OPEN.match(s)
            if m:
                cur = m.group(1).lower()
                cid, ctxt = P.corner_node(cur)
                add_r(PROC_ID, PROC_TXT, "Process", "defines_corner",
                      cid, ctxt, "Class", prov)
                continue
            if _LIB_END.match(s):
                cur = None
                continue
            if cur is None:
                continue
            im = _INC.match(s)
            if not im:
                continue
            dev = im.group(1)
            cid, ctxt = P.corner_node(cur)
            add_r(P.mk("model", NS + dev), NS + dev, "Model", "valid_at_corner",
                  cid, ctxt, "Class", prov)
            n += 1
    print(f"[sky130] {n} model->corner edges from sky130.lib.spice")


# ---------------------------------------------------------------------------
# D. geometry bin tables
# ---------------------------------------------------------------------------
def harvest_bins():
    n = 0
    for path in sorted(glob.glob(os.path.join(CELLS, "*", "*.bins.csv"))):
        rel = os.path.relpath(path, ROOT)
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            for i, row in enumerate(csv.DictReader(f)):
                dev = (row.get("device") or "").strip()
                bidx = (row.get("bin") or "").strip()
                if not dev or not bidx:
                    continue
                w, l = num(row.get("W")), num(row.get("L"))
                prov = f"sky130:{rel}#{i}"
                fam_id = P.mk("model", dev)
                bin_id = P.mk("model", f"{dev}.{bidx}")
                btxt = f"{dev} bin {bidx}"
                add_r(fam_id, dev, "Model", "has_model_bin", bin_id, btxt,
                      "Model", prov)
                for val, prop, rl in ((l, "channel_length", "valid_for_channel_length_bin"),
                                      (w, "channel_width", "valid_for_channel_width_bin")):
                    if val is None:
                        continue
                    b = P.bin_geometry(val, prop)   # bins.csv is already in um
                    if b:
                        add_r(bin_id, btxt, "Model", rl, b[0], b[1], "Bin", prov)
                n += 1
    print(f"[sky130] {n} geometry bins from bins.csv tables")


# ---------------------------------------------------------------------------
# E. BSIM4 model cards (typical corner only -- the ff/ss/sf/fs decks carry the
#    same structure with shifted parameters, so parsing all five would emit
#    five near-identical copies of one fact).
# ---------------------------------------------------------------------------
_CARD = re.compile(r"^\.model\s+(\S+?)\.(\d+)\s+(\S+)", re.I)
_PARAM = re.compile(r"^\+\s*([a-z0-9_]+)\s*=\s*([-\d][-\deE.+]*)\s*$", re.I)
_CARD_PARAMS = {
    "vth0": ("threshold_voltage", "V", 1.0),
    "toxe": ("gate_oxide_thickness", "nm", 1e9),
    "u0": ("low_field_mobility", "m2/Vs", 1.0),
    "rsh": ("sheet_resistance", "ohm/sq", 1.0),
}
_LEVEL_CLASS = {54: ("class:bsim4", "BSIM4"), 49: ("class:bsim3", "BSIM3"),
                3: ("class:mos_level3", "MOS level 3")}


def harvest_model_cards():
    n = 0
    for path in sorted(glob.glob(os.path.join(CELLS, "*", "*__tt.pm3.spice"))):
        rel = os.path.relpath(path, ROOT)
        cur, params = None, {}

        def flush():
            nonlocal cur, params, n
            if not cur:
                return
            fam, bidx = cur
            prov = f"sky130:{rel}#{fam}.{bidx}"
            fam_id = P.mk("model", fam)
            bin_id = P.mk("model", f"{fam}.{bidx}")
            btxt = f"{fam} bin {bidx}"
            add_r(fam_id, fam, "Model", "has_model_bin", bin_id, btxt,
                  "Model", prov)
            lvl = params.get("level")
            if lvl is not None and int(lvl) in _LEVEL_CLASS:
                cid, ctxt = _LEVEL_CLASS[int(lvl)]
                add_r(fam_id, fam, "Model", "has_model_formulation",
                      cid, ctxt, "Class", prov)
            tnom = params.get("tnom")
            if tnom is not None:
                tb = P.bin_temperature(tnom)
                if tb:
                    add_r(bin_id, btxt, "Model", "extracted_at_temperature_bin",
                          tb[0], tb[1], "Bin", prov)
            for lo_k, prop, rl in (("lmin", "channel_length", "valid_for_channel_length_bin"),
                                   ("wmin", "channel_width", "valid_for_channel_width_bin")):
                v = params.get(lo_k)
                if v is None:
                    continue
                b = P.bin_geometry(v * 1e6, prop)
                if b:
                    add_r(bin_id, btxt, "Model", rl, b[0], b[1], "Bin", prov)
            for pk, (cls, unit, scale) in _CARD_PARAMS.items():
                v = params.get(pk)
                if v is None:
                    continue
                mid = P.mk("meas", f"sky130_card_{fam}_{bidx}_{pk}")
                mtxt = f"{pk} of {fam} bin {bidx}"
                add_r(bin_id, btxt, "Model", "has_model_parameter",
                      mid, mtxt, "Measurement", prov)
                add_r(mid, mtxt, "Measurement", "characterizes_parameter",
                      f"class:{cls}", cls.replace("_", " "), "Class", prov)
                b = P.bin_decade(cls, v * scale, unit)
                if b:
                    add_r(mid, mtxt, "Measurement", "has_value_bin",
                          b[0], b[1], "Bin", prov)
            n += 1
            cur, params = None, {}

        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                s = line.rstrip()
                m = _CARD.match(s.strip())
                if m:
                    flush()
                    # cards are named "<device>__model.<bin>"; strip the
                    # "__model" tail so these bins are the SAME nodes as the
                    # ones bins.csv declares for "<device>.<bin>" -- otherwise
                    # the model hierarchy splits into two parallel namespaces.
                    fam = re.sub(r"__model$", "", m.group(1))
                    cur, params = (fam, m.group(2)), {}
                    continue
                if cur is None:
                    continue
                pm = _PARAM.match(s.strip())
                if pm:
                    try:
                        params[pm.group(1).lower()] = float(pm.group(2))
                    except ValueError:
                        pass
        flush()
    print(f"[sky130] {n} BSIM4 model cards parsed (tt corner)")


# ---------------------------------------------------------------------------
# F. technology LEF -> layers + numeric design rules
# ---------------------------------------------------------------------------
# LEF key -> (rule suffix, human predicate, kind)
_LEF_RULES = {
    "MINWIDTH": ("min_width", "minimum width", "dim"),
    "SPACING": ("min_spacing", "minimum spacing", "dim"),
    "AREA": ("min_area", "minimum area", "area"),
    "MINENCLOSEDAREA": ("min_enclosed_area", "minimum enclosed area", "area"),
    "PITCH": ("routing_pitch", "routing pitch", "dim"),
    "WIDTH": ("default_width", "default width", "dim"),
}


def harvest_tlef():
    if not os.path.exists(TLEF):
        print("[sky130] WARN: tech LEF missing")
        return
    prov_base = "sky130:tech/sky130_fd_pr.tlef"
    layer = None
    n_layer = n_rule = 0
    with open(TLEF, encoding="utf-8", errors="replace") as f:
        for ln, line in enumerate(f, start=1):
            s = line.strip()
            m = re.match(r"^LAYER\s+(\S+)\s*$", s)
            if m:
                layer = m.group(1)
                lid = P.mk("layer", layer)
                add_r(PROC_ID, PROC_TXT, "Process", "defines_layer",
                      lid, layer, "Layer", f"{prov_base}#{ln}")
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
                      f"class:{dm.group(1).lower()}",
                      dm.group(1).lower(), "Class", prov)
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
            rid = P.mk("rule", f"sky130_{layer}_{suffix}")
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
    print(f"[sky130] tech LEF: {n_layer} layers, {n_rule} numeric design rules")


# ---------------------------------------------------------------------------
# G. regression baselines -> reified measurement events
# ---------------------------------------------------------------------------
_BASELINE = re.compile(r"^(\S+)\s+([-\d.]+e[-+]?\d+)\s*$", re.I)
# testbench name -> (parameter class, human text, unit)
_TB = {
    "nfet_vth": ("threshold_voltage", "threshold voltage", "V"),
    "pfet_vth": ("threshold_voltage", "threshold voltage", "V"),
    "nfet5term_vth": ("threshold_voltage", "threshold voltage", "V"),
    "diode_vth": ("forward_voltage", "forward voltage", "V"),
    "resval_test": ("resistance", "resistance", "ohm"),
    "capval_test": ("capacitance", "capacitance", "F"),
    "cap4termval_test": ("capacitance", "capacitance", "F"),
    "mimcap_test": ("capacitance", "capacitance", "F"),
    "inductor_test": ("inductance", "inductance", "H"),
    "npn": ("current_gain", "current gain", ""),
    "pnp": ("current_gain", "current gain", ""),
}


def harvest_measurements():
    n = 0
    for path in sorted(glob.glob(os.path.join(CELLS, "*", "tests", "*_results.json"))):
        dev = os.path.basename(os.path.dirname(os.path.dirname(path)))
        if dev.startswith("rf_aura"):
            continue
        tests_dir = os.path.dirname(path)
        # the sibling testbench names the measurement method
        methods = set()
        for tb in glob.glob(os.path.join(tests_dir, "*__*.spice")):
            tail = os.path.basename(tb).rsplit("__", 1)[-1][:-len(".spice")]
            if tail in _TB:
                methods.add(tail)
        if len(methods) != 1:
            continue          # ambiguous or untyped -- skip rather than guess
        method = methods.pop()
        cls, ctxt, unit = _TB[method]

        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                doc = json.load(f)
        except (json.JSONDecodeError, OSError):
            continue
        rel = os.path.relpath(path, ROOT)
        for k, entry in enumerate(doc.get("baseline_entries") or []):
            bm = _BASELINE.match(str(entry).strip())
            if not bm:
                continue
            subject, val = bm.group(1), float(bm.group(2))
            prov = f"sky130:{rel}#{k}"
            mid = P.mk("meas", f"sky130_{subject}_{method}_{k}")
            mtxt = f"{ctxt} of {subject}"
            dev_id = P.mk("dev", dev)
            add_r(dev_id, dev, "Device", "has_measurement", mid, mtxt,
                  "Measurement", prov)
            add_r(mid, mtxt, "Measurement", "characterizes_parameter",
                  f"class:{cls}", ctxt, "Class", prov)
            add_r(mid, mtxt, "Measurement", "used_method",
                  f"class:{method}", method.replace("_", " "), "Class", prov)
            b = P.bin_decade(cls, val, unit)
            if b:
                add_r(mid, mtxt, "Measurement", "has_value_bin", b[0], b[1],
                      "Bin", prov)
            n += 1
    print(f"[sky130] {n} reified measurement events from regression baselines")


def main():
    harvest_devices()
    harvest_voltage_classes()
    harvest_corners()
    harvest_bins()
    harvest_model_cards()
    harvest_tlef()
    harvest_measurements()

    df = triples_to_frame(T)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    stats = write_processed(df, OUT)
    print(f"[sky130] {stats}")
    print(f"[sky130] relations: {sorted(df.relation_id.unique())}")


if __name__ == "__main__":
    main()
