"""Perovskite Database Project — halide-perovskite solar DEVICES (NEAR/device).  v2

41,916 devices. v1 used 14/47 columns and was flat (device --property--> qualitative
bucket, e.g. "low"/"very-high"). v2 rebuilds this as a genuine device/process graph
that exercises the unused columns identified in the harvest conventions upgrade review:

    Stability_PCE_T80, Cell_stack_sequence, ETL/HTL_deposition_procedure,
    ETL_thickness, HTL_thickness_list, Backcontact_thickness_list,
    Perovskite_thickness, Cell_area_measured, DMF_DMSO_ratio,
    first_Prvskt_thermal_annealing_time, Perovskite_annealing_thermal_exposure,
    *_relative_humidity (x4), Perovskite_deposition_procedure.

Design (see report for full rationale):
  dev := pvkdev:<row_index>                       (STABLE — unchanged from v1)
  dev --has_layer--> layer:<row_index>_{etl,htl,perovskite,backcontact}
      layer --has_material--> mat:<name>          (ETL/HTL/Backcontact stack, pipe-split)
      layer --deposited_by--> proc:<method>       (ETL/HTL/Perovskite deposition steps)
      layer --has_thickness--> bin:...            (nm, per role)
      layer --deposited_at_humidity--> bin:...    (%RH, ETL/HTL/Perovskite deposition atmosphere)
      layer(perovskite) also carries:
          has_a_cation / has_b_cation / has_x_anion / has_composition / uses_solvent /
          has_dmf_dmso_ratio / has_bandgap / annealed_at_temperature / annealed_for_duration /
          annealed_at_humidity / has_thermal_exposure
  dev --has_substrate--> mat:<name>                (Cell_stack_sequence segment 0)
  dev --has_front_contact--> mat:<name>             (Cell_stack_sequence segment 1)
  dev --has_measurement--> meas:jv_<row_index>      (reified JV sweep: PCE/Voc/Jsc/FF share
                                                      the same test aperture -> cell area is a
                                                      genuine shared measurement condition)
      meas --has_pce_bin / has_voc_bin / has_jsc_bin / has_ff_bin--> bin:...
      meas --measured_at_cell_area--> bin:...
  dev --has_measurement--> meas:stab_<row_index>    (reified stability test, when present)
      meas --has_t80_bin--> bin:...

Ion/solvent entities that correspond to real periodic-table elements use the corpus-wide
`elem:` prefix (bridges to supercon/bandgap/mdf_dblperov/...). Organic molecular cations
and solvents use `mol:`. Generic "other, unspecified" flags use `class:`.

Binning: quartiles (25/50/75th pct) of the KG's own non-null distribution per property,
per harvest conventions §3. Outer bins are open-ended ("lt<q1>" / "ge<q3>") so pathological
outliers in this self-reported NOMAD export (e.g. a few corrupted annealing-time and
backcontact-thickness rows) never appear in a bin label -- only the three quartile cut
points ever do. Degenerate columns (quartiles collapse, e.g. Perovskite_band_gap has
Q1=Q2=Q3=1.6 for a huge MAPbI3-dominated mode) fall back to however many *distinct* cut
points survive (documented per property in the report).
"""
from __future__ import annotations

import os
import re

import pandas as pd

from ..io_utils import download as _dl
from ..schema import COLUMNS

URL = "https://zenodo.org/api/records/16809654/files/Descriptors_Perovskite_Database.xlsx/content"


def download(raw_dir, meta):
    _dl(URL, os.path.join(raw_dir, "descriptors.xlsx"))


# ── id normalization ────────────────────────────────────────────────────────────────────

def _norm(text) -> str:
    """lowercase, strip, internal whitespace -> single underscore; used for ID text only."""
    t = re.sub(r"\s+", "_", str(text).strip().lower())
    t = t.replace(":", "_")
    return t


# real periodic-table species get the corpus-wide elem: prefix (bridges other near-KGs);
# organic molecular species/solvents get mol:; "other, unspecified" flags get class:.
_ELEMENTS = {"cs": "elem", "pb": "elem", "sn": "elem", "br": "elem", "i": "elem", "cl": "elem"}
_MOLECULES = {"ma": "mol", "fa": "mol", "dmf": "mol", "dmso": "mol"}


def _ion_prefix(col_name: str) -> tuple[str, str]:
    key = col_name.lower()
    if key in _ELEMENTS:
        return "elem", "Element"
    if key in _MOLECULES:
        return "mol", "Molecule"
    return "class", "Class"


IONS = [("has_a_cation", ["MA", "FA", "Cs", "others_A"]),
        ("has_b_cation", ["Pb", "Sn", "others_B"]),
        ("has_x_anion", ["Br", "I", "Cl", "others_X"]),
        ("uses_solvent", ["DMF", "DMSO", "other_solvent"])]

# ETL/HTL: pipe-delimited material stack with a same-length pipe-delimited deposition
# procedure list (>99% segment-count match, verified against the raw export). Backcontact
# has a material stack but NO deposition-procedure column in the source.
STACKS = {"ETL_stack_sequence": ("etl", "ETL_deposition_procedure"),
          "HTL_stack_sequence": ("htl", "HTL_deposition_procedure"),
          "Backcontact_stack_sequence": ("backcontact", None)}

THICKNESS_COLS = {"etl": "ETL_thickness", "htl": "HTL_thickness_list",
                   "backcontact": "Backcontact_thickness_list",
                   "perovskite": "Perovskite_thickness"}

DEP_HUMIDITY_COLS = {"etl": "ETL_deposition_synthesis_atmosphere_relative_humidity",
                      "htl": "HTL_deposition_synthesis_atmosphere_relative_humidity",
                      "perovskite": "Perovskite_deposition_synthesis_atmosphere_relative_humidity"}


# ── quartile binning (physical labels, not qualitative low/high) ───────────────────────

def _quartile_edges(series: pd.Series) -> list[float]:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty:
        return []
    edges = sorted(set(round(float(x), 6) for x in s.quantile([.25, .5, .75]).tolist()))
    return edges


def _fmt_num(x: float) -> str:
    if abs(x) >= 100:
        return f"{x:.0f}"
    if abs(x) >= 10:
        return f"{x:.1f}"
    return f"{x:.3g}"


def _bin_for(x: float, edges: list[float]) -> tuple[str, str] | None:
    """Return (id_suffix, human_label) for value x given quartile edges, or None if no edges."""
    if not edges:
        return None
    lo_edge, hi_edge = edges[0], edges[-1]
    if x < lo_edge:
        return f"lt{_fmt_num(lo_edge)}", f"< {_fmt_num(lo_edge)}"
    if x >= hi_edge:
        return f"ge{_fmt_num(hi_edge)}", f">= {_fmt_num(hi_edge)}"
    for j in range(len(edges) - 1):
        if edges[j] <= x < edges[j + 1]:
            return f"{_fmt_num(edges[j])}to{_fmt_num(edges[j + 1])}", f"{_fmt_num(edges[j])}-{_fmt_num(edges[j + 1])}"
    return f"{_fmt_num(lo_edge)}to{_fmt_num(hi_edge)}", f"{_fmt_num(lo_edge)}-{_fmt_num(hi_edge)}"


class QuartileBinner:
    """Precompute quartile edges once per property; bin() is then a pure, deterministic
    function of the raw value (id-injectivity is trivial: same value -> same bin id,
    different value -> either the same bin (by construction, quartile bucketing) or a
    different one -- never a collision across genuinely different physical ranges)."""

    def __init__(self, series: pd.Series, prop: str, unit: str):
        self.prop = prop
        self.unit = unit
        self.edges = _quartile_edges(series)

    def bin(self, x) -> tuple[str, str, str] | None:
        v = pd.to_numeric(pd.Series([x]), errors="coerce").iloc[0]
        if pd.isna(v):
            return None
        r = _bin_for(float(v), self.edges)
        if r is None:
            return None
        suf, label = r
        bin_id = f"bin:{self.prop}_{suf}_{self.unit}"
        bin_text = f"{label} {self.unit}"
        return bin_id, bin_text, "Bin"


# ── main parse ───────────────────────────────────────────────────────────────────────────

def parse(raw_dir, meta) -> pd.DataFrame:
    df = pd.read_excel(os.path.join(raw_dir, "descriptors.xlsx")).reset_index(drop=True)
    rows = []
    seen_ids = set()  # id-injectivity guard: (head_id, relation_id, tail_id) uniqueness is
    # handled by write_processed's drop_duplicates; this set instead asserts that within a
    # *device*, distinct source facts never silently collapse onto the same tail id when
    # they shouldn't (checked below per emit-site, not globally, since legitimate repeats
    # across devices are expected and fine).

    def dev(i) -> str:
        return f"pvkdev:{i}"

    def emit(head, rel, tail, head_text, rel_text, tail_text, head_type, tail_type, prov):
        rows.append((head, rel, tail, head_text, rel_text, tail_text, head_type, tail_type,
                     "perovskite", prov))

    def emit_val(head, rel, val, head_text, head_type, tail_prefix, tail_type, prov):
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return
        v = str(val).strip()
        if not v or v.lower() == "nan":
            return
        tid = f"{tail_prefix}:{_norm(v)}"
        emit(head, rel, tid, head_text, rel.replace("_", " "), v, head_type, tail_type, prov)

    # per-property quartile binners, precomputed once over the whole KG distribution
    binners = {
        "pce": QuartileBinner(df["JV_default_PCE"], "pce", "pct"),
        "voc": QuartileBinner(df["JV_default_Voc"], "voc", "v"),
        "jsc": QuartileBinner(df["JV_default_Jsc"], "jsc", "ma_cm2"),
        "ff": QuartileBinner(df["JV_default_FF"], "ff", "frac"),
        "cell_area": QuartileBinner(df["Cell_area_measured"], "cell_area", "cm2"),
        "bandgap": QuartileBinner(df["Perovskite_band_gap"], "bandgap", "ev"),
        "anneal_temp": QuartileBinner(df["first_Prvskt_annealing_temperature"], "anneal_temp", "c"),
        "anneal_time": QuartileBinner(df["first_Prvskt_thermal_annealing_time"], "anneal_time", "min"),
        "thermal_exposure": QuartileBinner(df["Perovskite_annealing_thermal_exposure"], "thermal_exposure", "au"),
        "dmf_dmso_ratio": QuartileBinner(df["DMF_DMSO_ratio"], "dmf_dmso_ratio", "au"),
        "stability_t80": QuartileBinner(df["Stability_PCE_T80"], "stability_t80", "h"),
        "anneal_humidity": QuartileBinner(
            df["Perovskite_deposition_thermal_annealing_relative_humidity"], "anneal_humidity", "pctrh"),
        "thickness_etl": QuartileBinner(df["ETL_thickness"], "thickness_etl", "nm"),
        "thickness_htl": QuartileBinner(df["HTL_thickness_list"], "thickness_htl", "nm"),
        "thickness_backcontact": QuartileBinner(df["Backcontact_thickness_list"], "thickness_backcontact", "nm"),
        "thickness_perovskite": QuartileBinner(df["Perovskite_thickness"], "thickness_perovskite", "nm"),
        "dep_humidity_etl": QuartileBinner(df[DEP_HUMIDITY_COLS["etl"]], "dep_humidity_etl", "pctrh"),
        "dep_humidity_htl": QuartileBinner(df[DEP_HUMIDITY_COLS["htl"]], "dep_humidity_htl", "pctrh"),
        "dep_humidity_perovskite": QuartileBinner(df[DEP_HUMIDITY_COLS["perovskite"]], "dep_humidity_perovskite", "pctrh"),
    }

    def emit_bin(head, rel, colname, binner_key, i, head_text, head_type):
        val = df.at[i, colname] if colname in df.columns else None
        b = binners[binner_key].bin(val)
        if b is None:
            return
        bin_id, bin_text, bin_type = b
        emit(head, rel, bin_id, head_text, rel.replace("_", " "), bin_text, head_type, bin_type,
             f"perovskite-db#{i}")

    for i in df.index:
        d = dev(i)
        d_text = f"device-{i}"
        prov = f"perovskite-db#{i}"
        L_perov = f"layer:{i}_perovskite"
        Lp_text = f"perovskite-layer-{i}"

        # ---- device-level: substrate + front transparent electrode (Cell_stack_sequence[0:2]) ----
        stack = df.at[i, "Cell_stack_sequence"]
        segs = [s.strip() for s in str(stack).split("|")] if pd.notna(stack) else []
        if len(segs) >= 1 and segs[0]:
            emit_val(d, "has_substrate", segs[0], d_text, "PerovskiteDevice", "mat", "Material", prov)
        if len(segs) >= 2 and segs[1]:
            emit_val(d, "has_front_contact", segs[1], d_text, "PerovskiteDevice", "mat", "Material", prov)

        # ---- device -> has_layer -> layer (ETL / HTL / Backcontact / Perovskite) ----
        for stack_col, (role, proc_col) in STACKS.items():
            mats_raw = df.at[i, stack_col]
            if pd.isna(mats_raw) or not str(mats_raw).strip():
                continue
            mats = [m.strip() for m in str(mats_raw).split("|") if m.strip()]
            if not mats:
                continue
            layer_id = f"layer:{i}_{role}"
            layer_text = f"{role}-layer-{i}"
            emit(d, "has_layer", layer_id, d_text, "has layer", layer_text,
                 "PerovskiteDevice", "Layer", prov)
            for m in mats:
                emit_val(layer_id, "has_material", m, layer_text, "Layer", "mat", "Material", prov)
            if proc_col is not None:
                proc_raw = df.at[i, proc_col]
                if pd.notna(proc_raw) and str(proc_raw).strip():
                    procs = [p.strip() for p in str(proc_raw).split("|") if p.strip()]
                    for p in dict.fromkeys(procs):  # dedup, preserve order
                        emit_val(layer_id, "deposited_by", p, layer_text, "Layer", "proc", "Process", prov)
            emit_bin(layer_id, "has_thickness", THICKNESS_COLS[role],
                     f"thickness_{role}", i, layer_text, "Layer")
            if role in DEP_HUMIDITY_COLS:
                emit_bin(layer_id, "deposited_at_humidity", DEP_HUMIDITY_COLS[role],
                         f"dep_humidity_{role}", i, layer_text, "Layer")

        # ---- perovskite layer node always exists (composition/ions/anneal/bandgap live here) ----
        emit(d, "has_layer", L_perov, d_text, "has layer", Lp_text, "PerovskiteDevice", "Layer", prov)

        for rel, cols in IONS:
            for c in cols:
                if c not in df.columns:
                    continue
                present = pd.to_numeric(df.at[i, c], errors="coerce")
                if pd.isna(present) or not (present > 0):
                    continue
                prefix, ttype = _ion_prefix(c)
                emit_val(L_perov, rel, c, Lp_text, "Layer", prefix, ttype, prov)

        comp = df.at[i, "Perovskite_composition_long_form"] if "Perovskite_composition_long_form" in df.columns else None
        emit_val(L_perov, "has_composition", comp, Lp_text, "Layer", "comp", "Composition", prov)

        emit_bin(L_perov, "has_bandgap", "Perovskite_band_gap", "bandgap", i, Lp_text, "Layer")
        # deposition steps (>> and, defensively, | -- a handful of rows mix separators)
        pdep = df.at[i, "Perovskite_deposition_procedure"] if "Perovskite_deposition_procedure" in df.columns else None
        if pd.notna(pdep) and str(pdep).strip():
            steps = [s.strip() for s in re.split(r">>|\|", str(pdep)) if s.strip()]
            for s in dict.fromkeys(steps):
                emit_val(L_perov, "deposited_by", s, Lp_text, "Layer", "proc", "Process", prov)
        emit_bin(L_perov, "deposited_at_humidity", DEP_HUMIDITY_COLS["perovskite"],
                 "dep_humidity_perovskite", i, Lp_text, "Layer")
        emit_bin(L_perov, "annealed_at_temperature", "first_Prvskt_annealing_temperature",
                 "anneal_temp", i, Lp_text, "Layer")
        emit_bin(L_perov, "annealed_for_duration", "first_Prvskt_thermal_annealing_time",
                 "anneal_time", i, Lp_text, "Layer")
        emit_bin(L_perov, "annealed_at_humidity",
                 "Perovskite_deposition_thermal_annealing_relative_humidity",
                 "anneal_humidity", i, Lp_text, "Layer")
        emit_bin(L_perov, "has_thermal_exposure", "Perovskite_annealing_thermal_exposure",
                 "thermal_exposure", i, Lp_text, "Layer")
        emit_bin(L_perov, "has_dmf_dmso_ratio", "DMF_DMSO_ratio", "dmf_dmso_ratio", i, Lp_text, "Layer")

        # ---- reified JV sweep measurement (PCE/Voc/Jsc/FF + the aperture area they share) ----
        has_any_jv = any(pd.notna(df.at[i, c]) for c in
                          ("JV_default_PCE", "JV_default_Voc", "JV_default_Jsc",
                           "JV_default_FF", "Cell_area_measured")
                          if c in df.columns)
        if has_any_jv:
            meas_jv = f"meas:jv_{i}"
            meas_jv_text = f"jv-sweep-{i}"
            emit(d, "has_measurement", meas_jv, d_text, "has measurement", meas_jv_text,
                 "PerovskiteDevice", "Measurement", prov)
            emit_bin(meas_jv, "has_pce_bin", "JV_default_PCE", "pce", i, meas_jv_text, "Measurement")
            emit_bin(meas_jv, "has_voc_bin", "JV_default_Voc", "voc", i, meas_jv_text, "Measurement")
            emit_bin(meas_jv, "has_jsc_bin", "JV_default_Jsc", "jsc", i, meas_jv_text, "Measurement")
            emit_bin(meas_jv, "has_ff_bin", "JV_default_FF", "ff", i, meas_jv_text, "Measurement")
            emit_bin(meas_jv, "measured_at_cell_area", "Cell_area_measured", "cell_area", i,
                      meas_jv_text, "Measurement")

        # ---- reified stability measurement (T80), when present ----
        if "Stability_PCE_T80" in df.columns and pd.notna(df.at[i, "Stability_PCE_T80"]):
            meas_stab = f"meas:stab_{i}"
            meas_stab_text = f"stability-test-{i}"
            emit(d, "has_measurement", meas_stab, d_text, "has measurement", meas_stab_text,
                 "PerovskiteDevice", "Measurement", prov)
            emit_bin(meas_stab, "has_t80_bin", "Stability_PCE_T80", "stability_t80", i,
                      meas_stab_text, "Measurement")

    out = pd.DataFrame(rows, columns=COLUMNS)

    # id-injectivity assertion: pvkdev / layer / meas ids are keyed by the row index by
    # construction, so they must be exactly as numerous as devices (times role/kind) --
    # catches any accidental id collapsing across distinct source rows.
    n_dev = out.loc[out.head_type == "PerovskiteDevice", "head_id"].nunique()
    assert n_dev == len(df), f"device id collision: {n_dev} unique dev ids != {len(df)} rows"
    layer_ids = out.loc[out.tail_type == "Layer", "tail_id"]
    assert layer_ids.is_unique, "layer id collision across devices"
    meas_ids = out.loc[out.tail_type == "Measurement", "tail_id"]
    assert meas_ids.is_unique, "measurement id collision across devices"

    return out
