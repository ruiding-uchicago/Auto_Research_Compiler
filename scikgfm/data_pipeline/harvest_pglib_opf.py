"""Harvest the PGLib-OPF power-grid benchmark cases into the unified KG schema.

Source repository (CC-BY-4.0 data, MIT code)
---------------------------------------------
    git clone --depth 1 https://github.com/power-grid-lib/pglib-opf.git

Zenodo archive DOI: 10.5281/zenodo.3237810

License (verified by reading the source files)
----------------------------------------------
Every .m file header states:
    "Licensed under the Creative Commons Attribution 4.0 International
     license, http://creativecommons.org/licenses/by/4.0/"
This is CC-BY-4.0 as listed in the GitHub README and confirmed per-file.
CC-BY-4.0 is on the the harvest conventions permitted list; redistribution is allowed.

What is extracted, and from which files
---------------------------------------
66 base-case MATPOWER .m files (pglib_opf_case*.m), excluding /api and /sad
stress variants (none present in v23.07).  Each file defines three matrices:

    mpc.bus    [bus_i, type, Pd, Qd, Gs, Bs, area, Vm, Va, baseKV, zone, Vmax, Vmin]
    mpc.gen    [bus, Pg, Qg, Qmax, Qmin, Vg, mBase, status, Pmax, Pmin]
    mpc.branch [fbus, tbus, r, x, b, rateA, rateB, rateC, ratio, angle, status, angmin, angmax]

Relations emitted (all 7 required):
    case     --contains_bus-->     bus
    branch   --from_bus-->         bus
    branch   --to_bus-->           bus
    generator --attached_to-->     bus
    load     --attached_to-->      bus
    generator --has_capacity_bin-->  bin   (Pmax in MW)
    bus      --has_voltage_level_bin--> bin  (baseKV in kV)

Entity IDs (stable, deterministic):
    case:<case_name>           e.g. case:case14_ieee
    bus:<case_name>_<bus_i>    e.g. bus:case14_ieee_1
    branch:<case_name>_<i>     e.g. branch:case14_ieee_1  (1-indexed row)
    gen:<case_name>_<i>        e.g. gen:case14_ieee_1     (1-indexed row)
    load:<case_name>_<bus_i>   e.g. load:case14_ieee_4    (buses with Pd>0 or Qd>0)
    bin:<property>_<lo>_<hi>_<unit>

Binning (harvest conventions §3)
--------------------------
Quartiles computed corpus-wide (across all 66 cases, all buses/generators):
  - Generator Pmax (MW): 4 quartile bins
  - Bus baseKV (kV): 4 quartile bins
Edges are cut at [Q0, Q1, Q2, Q3, Q4] = [min, 25th, 50th, 75th, max].
Bin id format: bin:gen_capacity_<lo>_<hi>_mw  /  bin:voltage_level_<lo>_<hi>_kv
Generators with Pmax <= 0 (synchronous condensers / reactive-only) are assigned
    a synthetic bin bin:gen_capacity_0_0_mw rather than dropped.

Reification (harvest conventions §4)
------------------------------
No measurement conditions (temperature/pressure/method) exist in OPF data.
Plain triples are used throughout — no reification needed.

Not a trajectory dataset, so harvest conventions §5 does not apply.

New entity prefixes used (beyond the spec's standard list):
    case:  — a grid network case (test system)
    grid:  — NOT used; "case:" chosen as the natural identifier
    load:  — a load entity at a bus (Pd>0 or Qd>0)
    (bus:, branch:, gen: are clear from context; none of the spec prefixes fit)

Skipped:
    Branches with status=0 (offline) — still included; they carry topology structure.
    Buses with type=4 (isolated) — included; they appear in one case and the
      topology is still valid.
    mpc.gencost and mpc.load* tables — cost coefficients are model-fitting
      parameters without physical-entity semantics; load objects have no
      separate MATPOWER table, load presence is read from Pd/Qd.
    Cases have no individual year/DOI fields — year and doi omitted from triples.

Run:
    python -m data_pipeline.harvest_pglib_opf
"""
from __future__ import annotations

import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data_pipeline.schema import Triple, triples_to_frame, write_processed

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "pglib_opf")
OUT = os.path.join(DATA_ROOT, "processed", "pglib_opf")

KG = "pglib_opf"

# ---------------------------------------------------------------------------
# MATPOWER .m file parser
# ---------------------------------------------------------------------------
# Column definitions (0-indexed)
# mpc.bus:    bus_i(0) type(1) Pd(2) Qd(3) ... baseKV(9) ... Vmax(11) Vmin(12)
# mpc.gen:    bus(0) Pg(1) Qg(2) Qmax(3) Qmin(4) Vg(5) mBase(6) status(7) Pmax(8) Pmin(9)
# mpc.branch: fbus(0) tbus(1) r(2) x(3) b(4) rateA(5) rateB(6) rateC(7) ratio(8) angle(9) status(10)

_MATRIX_OPEN = re.compile(r"^mpc\.(bus|gen|branch|gencost)\s*=\s*\[")
_MATRIX_CLOSE = re.compile(r"^\s*\]\s*;")
_DATA_LINE = re.compile(r"^[\s\d.e+\-]+$")


def parse_matpower(path: str) -> dict[str, list[list[float]]]:
    """Return dict of matrix name -> list of rows (each row is a list of floats)."""
    matrices: dict[str, list[list[float]]] = {}
    current: str | None = None
    buf: list[list[float]] = []

    with open(path, encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.strip()
            # Strip inline comments (% ...)
            comment_pos = line.find("%")
            if comment_pos >= 0:
                line = line[:comment_pos].strip()

            m = _MATRIX_OPEN.match(line)
            if m:
                current = m.group(1)
                buf = []
                continue

            if current is not None:
                if _MATRIX_CLOSE.match(line):
                    matrices[current] = buf
                    current = None
                    buf = []
                    continue
                # data rows: strip semicolons, split on whitespace
                row_str = line.rstrip(";").strip()
                if not row_str:
                    continue
                try:
                    vals = [float(v) for v in row_str.split()]
                    if vals:
                        buf.append(vals)
                except ValueError:
                    pass  # continuation lines or malformed text
    return matrices


def case_name_from_path(path: str) -> str:
    """pglib_opf_case14_ieee.m -> case14_ieee"""
    base = os.path.basename(path)
    name = base.replace("pglib_opf_", "").replace(".m", "")
    return name


# ---------------------------------------------------------------------------
# First pass: collect all numeric values for corpus-wide quartile binning
# ---------------------------------------------------------------------------

def collect_globals(m_files: list[str]) -> tuple[list[float], list[float]]:
    """Return (all_pmax_values, all_basekv_values) across all cases."""
    all_pmax: list[float] = []
    all_kv: list[float] = []
    for path in m_files:
        mats = parse_matpower(path)
        for row in mats.get("bus", []):
            if len(row) > 9:
                all_kv.append(row[9])
        for row in mats.get("gen", []):
            if len(row) > 8:
                all_pmax.append(row[8])  # Pmax
    return all_pmax, all_kv


def make_quartile_bins(values: list[float], prefix: str, unit: str,
                       decimals: int = 1) -> dict[float, tuple[str, str, str, str]]:
    """
    Compute quartile edges and return a dict mapping each value to its bin tuple:
        (bin_id, bin_text, bin_lo_str, bin_hi_str)
    Bins: [Q0-Q1), [Q1-Q2), [Q2-Q3), [Q3-Q4] (last is closed).
    Values <= 0 get a special 'zero' bin.
    """
    arr = np.array([v for v in values if v > 0], dtype=float)
    q = np.quantile(arr, [0.0, 0.25, 0.50, 0.75, 1.0])
    # Round edges to readable numbers
    edges = [round(float(x), decimals) for x in q]
    # Deduplicate while preserving order
    seen: list[float] = []
    for e in edges:
        if not seen or e > seen[-1]:
            seen.append(e)
    edges = seen

    def fmt(v: float) -> str:
        if v == int(v):
            return str(int(v))
        return f"{v:.{decimals}f}"

    bins: list[tuple[str, str]] = []  # (id, text)
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        bid = f"bin:{prefix}_{fmt(lo)}_{fmt(hi)}_{unit}"
        btxt = f"{fmt(lo)}-{fmt(hi)} {unit}"
        bins.append((bid, btxt))

    result: dict[float, tuple[str, str, str, str]] = {}
    for v in values:
        if v <= 0:
            bid = f"bin:{prefix}_0_0_{unit}"
            btxt = f"0 {unit}"
            result[v] = (bid, btxt, "0", "0")
            continue
        for i, (lo, hi) in enumerate(zip(edges[:-1], edges[1:])):
            if v <= hi or i == len(edges) - 2:
                bid, btxt = bins[i]
                result[v] = (bid, btxt, fmt(lo), fmt(hi))
                break
    return result


# ---------------------------------------------------------------------------
# Second pass: build triples for each case
# ---------------------------------------------------------------------------

def build_triples(m_files: list[str],
                  pmax_bins: dict[float, tuple[str, str, str, str]],
                  kv_bins: dict[float, tuple[str, str, str, str]]) -> list[Triple]:

    T: list[Triple] = []

    def add(head_id, rel_id, tail_id, head_text, rel_text, tail_text,
            head_type, tail_type, prov):
        T.append(Triple(
            head_id=head_id, relation_id=rel_id, tail_id=tail_id,
            head_text=head_text, relation_text=rel_text, tail_text=tail_text,
            head_type=head_type, tail_type=tail_type,
            source_domain=KG, provenance=prov,
        ))

    for path in sorted(m_files):
        cn = case_name_from_path(path)
        case_id = f"case:{cn}"
        case_txt = cn.replace("_", " ")
        prov_base = f"pglib_opf:{cn}"

        mats = parse_matpower(path)

        buses = mats.get("bus", [])
        gens = mats.get("gen", [])
        branches = mats.get("branch", [])

        # --- bus rows ---
        bus_id_map: dict[int, str] = {}  # bus_i -> entity id
        for row in buses:
            if len(row) < 10:
                continue
            bus_i = int(row[0])
            base_kv = row[9]
            bus_eid = f"bus:{cn}_{bus_i}"
            bus_txt = f"Bus {bus_i} ({cn})"
            bus_id_map[bus_i] = bus_eid

            # (case, contains_bus, bus)
            add(case_id, "contains_bus", bus_eid,
                case_txt, "contains bus", bus_txt,
                "GridCase", "Bus", f"{prov_base}:bus#{bus_i}")

            # (bus, has_voltage_level_bin, bin)
            kv_val = round(base_kv, 1)
            if kv_val in kv_bins:
                bid, btxt, _, _ = kv_bins[kv_val]
            else:
                # find closest
                closest = min(kv_bins.keys(), key=lambda k: abs(k - kv_val))
                bid, btxt, _, _ = kv_bins[closest]
            add(bus_eid, "has_voltage_level_bin", bid,
                bus_txt, "has voltage level bin", btxt,
                "Bus", "Bin", f"{prov_base}:bus#{bus_i}")

        # --- load entities from bus rows ---
        for row in buses:
            if len(row) < 4:
                continue
            bus_i = int(row[0])
            pd, qd = row[2], row[3]
            if pd != 0.0 or qd != 0.0:
                bus_eid = bus_id_map.get(bus_i)
                if bus_eid is None:
                    continue
                load_eid = f"load:{cn}_{bus_i}"
                load_txt = f"Load at bus {bus_i} ({cn})"
                # (load, attached_to, bus)
                add(load_eid, "attached_to", bus_eid,
                    load_txt, "attached to", bus_id_map[bus_i].replace("bus:", "bus "),
                    "Load", "Bus", f"{prov_base}:load#{bus_i}")

        # --- generator rows ---
        for idx, row in enumerate(gens, start=1):
            if len(row) < 9:
                continue
            gen_bus = int(row[0])
            pmax = row[8]
            gen_eid = f"gen:{cn}_{idx}"
            gen_txt = f"Generator {idx} ({cn})"
            bus_eid = bus_id_map.get(gen_bus)

            if bus_eid is not None:
                # (generator, attached_to, bus)
                add(gen_eid, "attached_to", bus_eid,
                    gen_txt, "attached to", f"Bus {gen_bus} ({cn})",
                    "Generator", "Bus", f"{prov_base}:gen#{idx}")

            # (generator, has_capacity_bin, bin)
            pmax_r = round(pmax, 1)
            if pmax_r in pmax_bins:
                bid, btxt, _, _ = pmax_bins[pmax_r]
            else:
                closest = min(pmax_bins.keys(), key=lambda k: abs(k - pmax_r))
                bid, btxt, _, _ = pmax_bins[closest]
            add(gen_eid, "has_capacity_bin", bid,
                gen_txt, "has capacity bin", btxt,
                "Generator", "Bin", f"{prov_base}:gen#{idx}")

        # --- branch rows ---
        for idx, row in enumerate(branches, start=1):
            if len(row) < 2:
                continue
            fbus = int(row[0])
            tbus = int(row[1])
            branch_eid = f"branch:{cn}_{idx}"
            branch_txt = f"Branch {idx} ({cn})"

            fbus_eid = bus_id_map.get(fbus)
            tbus_eid = bus_id_map.get(tbus)

            if fbus_eid is not None:
                add(branch_eid, "from_bus", fbus_eid,
                    branch_txt, "from bus", f"Bus {fbus} ({cn})",
                    "Branch", "Bus", f"{prov_base}:branch#{idx}")
            if tbus_eid is not None:
                add(branch_eid, "to_bus", tbus_eid,
                    branch_txt, "to bus", f"Bus {tbus} ({cn})",
                    "Branch", "Bus", f"{prov_base}:branch#{idx}")

    return T


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    m_files = sorted(
        p for p in (os.path.join(RAW, f) for f in os.listdir(RAW) if f.endswith(".m"))
        if "_api" not in os.path.basename(p) and "_sad" not in os.path.basename(p)
    )
    print(f"[pglib_opf] found {len(m_files)} base-case .m files")

    # Pass 1: gather corpus-wide values for quantile binning
    print("[pglib_opf] pass 1: collecting generator Pmax and bus baseKV values ...")
    all_pmax, all_kv = collect_globals(m_files)
    print(f"[pglib_opf]   {len(all_pmax)} generator rows, {len(all_kv)} bus rows")

    pmax_bins = make_quartile_bins(all_pmax, "gen_capacity", "mw", decimals=1)
    kv_bins   = make_quartile_bins(all_kv,   "voltage_level", "kv", decimals=1)

    unique_pmax_bins = sorted({v[0] for v in pmax_bins.values()})
    unique_kv_bins   = sorted({v[0] for v in kv_bins.values()})
    print(f"[pglib_opf]   Pmax bins ({len(unique_pmax_bins)}): "
          + ", ".join(b.split("bin:")[1] for b in unique_pmax_bins))
    print(f"[pglib_opf]   baseKV bins ({len(unique_kv_bins)}): "
          + ", ".join(b.split("bin:")[1] for b in unique_kv_bins))

    # Pass 2: build all triples
    print("[pglib_opf] pass 2: building triples ...")
    T = build_triples(m_files, pmax_bins, kv_bins)

    df = triples_to_frame(T)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)

    # harvest conventions §6 cap: ~2M triples.  If over, subsample deterministically.
    # Strategy: prefer structural triples (contains_bus, from_bus, to_bus,
    # attached_to) over bin annotation triples (has_capacity_bin,
    # has_voltage_level_bin), then randomly downsample within the annotation
    # group until total <= 2_000_000.  Fixed seed = 42.
    CAP = 2_000_000
    if len(df) > CAP:
        rng = np.random.default_rng(42)
        # separate structural vs. annotation edges
        STRUCTURAL = {"contains_bus", "from_bus", "to_bus", "attached_to"}
        mask_struct = df.relation_id.isin(STRUCTURAL)
        df_struct = df[mask_struct].reset_index(drop=True)
        df_annot  = df[~mask_struct].reset_index(drop=True)
        n_keep = CAP - len(df_struct)
        if n_keep >= len(df_annot):
            pass  # no sampling needed
        else:
            idx = rng.choice(len(df_annot), size=max(n_keep, 0), replace=False)
            idx.sort()
            df_annot = df_annot.iloc[idx].reset_index(drop=True)
        df = pd.concat([df_struct, df_annot], ignore_index=True)
        print(f"[pglib_opf] subsampled to {len(df):,} triples (seed=42, "
              f"kept {len(df_struct):,} structural + {len(df_annot):,} annotation)")

    stats = write_processed(df, OUT)
    print(f"[pglib_opf] {stats}")
    print(f"[pglib_opf] relations: {sorted(df.relation_id.unique())}")


if __name__ == "__main__":
    main()
