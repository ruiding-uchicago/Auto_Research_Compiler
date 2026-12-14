"""Phase 0 harvest — SQuADDS superconducting-qubit design/simulation KG (id="squadds").

Source
------
SQuADDS: Superconducting Qubit And Device Design/Simulation database.
  - HuggingFace dataset: https://huggingface.co/datasets/SQuADDS/SQuADDS_DB
  - GitHub: https://github.com/LFL-Lab/SQuADDS
  - Paper: arXiv:2312.13483 (Shanto et al., 2024)
  - License: MIT (verified from GitHub README and HuggingFace dataset card)

Dataset structure (5 configs, all downloaded):
  - qubit-TransmonCross-cap_matrix:          1 934 rows  (Q3D cap-matrix simulations)
  - cavity_claw-RouteMeander-eigenmode:      1 216 rows  (HFSS eigenmode simulations)
  - coupler-NCap-cap_matrix:                   894 rows  (Q3D cap-matrix, NCap geometry)
  - coupler-CapNInterdigitalTee-cap_matrix:    894 rows  (Q3D cap-matrix, interdigital geometry)
  - measured_device_database:                    3 rows  (fabricated/measured devices, skipped — see below)

Why measured_device_database is skipped:
  Only 3 rows with highly heterogeneous nested JSON structures (1–6 sub-qubits per device).
  Including 3 rows would contribute fewer than 20 triples and add parsing complexity
  with essentially zero statistical value. The 4 simulation configs provide 4,938 rows.

KG schema
---------
Entities
  dev:<id>                           Device (each simulated or designed component)
  class:componenttype/<slug>         ComponentType  (transmon | resonator | coupler)
  bin:<property>_<quartile_label>    Bin  (quartile-binned continuous parameters)

Relations (7 total):
  of_component_type             → class:componenttype/<slug>          (all configs)
  has_qubit_frequency_bin       → bin:qubit_freq_<label>              (qubit config only)
  has_anharmonicity_bin         → bin:anharmonicity_<label>           (qubit config only)
  has_resonator_frequency_bin   → bin:resonator_freq_<label>          (cavity config only)
  has_kappa_bin                 → bin:kappa_<label>                   (cavity config only)
  has_coupling_g_bin            → bin:qubit_coupling_cap_<label>      (qubit: cross_to_claw fF)
                                → bin:coupler_coupling_cap_<label>    (coupler: top_to_bottom fF)
  has_geometry_param            → bin:<geom_param>_<label>            (all configs)

Continuous-value binning method
---------------------------------
All continuous parameters are binned to per-dataset quartiles (25th / 50th / 75th percentile
as bin edges). Labels: very_low (Q1), low (Q1-Q2), high (Q2-Q3), very_high (Q4).
This is documented per-property in the _QUARTILE_LABELS constant.

Physics derivations (qubit config)
-----------------------------------
From the Q3D capacitance-matrix simulation results (in fF) and Josephson inductance L_J (in H):
  C_Σ   = cross_to_ground + cross_to_claw   [total qubit capacitance, fF → F]
  EC/h  = e² / (2 × C_Σ × h)               [charging energy in Hz]
  EJ/h  = (Φ₀/(2π))² / (L_J × h)          [Josephson energy in Hz]
  f_q   = (√(8·EJ/h·EC/h) − EC/h) / 1e9   [qubit frequency in GHz]
  α     = −EC/h / 1e6                       [anharmonicity in MHz, always negative]

Reference: Koch et al. (2007) PRA 76, 042319 (transmon Hamiltonian).
L_J is uniform across the dataset (9.7 nH), so all variation in f_q and α comes
from geometry-driven variation in the capacitance matrix.

Geometry parameters harvested per config:
  Qubit:  cross_length (µm), claw_length (µm)
          [cross_width and cross_gap are fixed at 30 µm → skipped as non-informative]
  Cavity: total_length (µm), coupling_length (µm), claw_length (µm)
  Coupler (NCap + CapN): finger_count (integer), finger_length (µm), cap_gap (µm)

Note on NCap vs CapNInterdigitalTee:
  These two coupler configurations have identical cap-matrix results AND design_options;
  they differ only in the coupler_type metadata field. Both are included as separate device
  entities with of_component_type → class:componenttype/coupler.

Output
------
  data/processed/squadds/triples.parquet   (12 cols)
  data/processed/squadds/entities.tsv      (id, text, type)
  data/processed/squadds/relations.tsv     (relation_id, relation_text)

Raw data cached at:
  data/raw/squadds/<config>.parquet        (HuggingFace Parquet export)

Run:
    python -m data_pipeline.harvest_squadds
"""
from __future__ import annotations

import os
import re
import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed", "squadds")
RAW = os.path.join(DATA_ROOT, "raw", "squadds")

SOURCE_DOMAIN = "squadds"

# ---------------------------------------------------------------------------
# Physical constants (CODATA 2018)
# ---------------------------------------------------------------------------
_e = 1.602176634e-19   # C  (elementary charge)
_h = 6.62607015e-34    # J·s
_Phi0 = 2.067833848e-15  # Wb = h/(2e), magnetic flux quantum

# Josephson inductance — fixed at 9.7 nH across all 1 934 qubit rows
_L_J_H = 9.7e-9  # H
_EJ_over_h = (_Phi0 / (2 * np.pi)) ** 2 / (_L_J_H * _h)  # Hz  ≈ 16.85 GHz

# ---------------------------------------------------------------------------
# HuggingFace dataset config names
# ---------------------------------------------------------------------------
_HF_REPO = "SQuADDS/SQuADDS_DB"
_CONFIGS = {
    "qubit": "qubit-TransmonCross-cap_matrix",
    "cavity": "cavity_claw-RouteMeander-eigenmode",
    "ncap": "coupler-NCap-cap_matrix",
    "capn": "coupler-CapNInterdigitalTee-cap_matrix",
}

# ---------------------------------------------------------------------------
# Relations vocabulary
# ---------------------------------------------------------------------------
RELATIONS = {
    "of_component_type":           "of component type",
    "has_qubit_frequency_bin":     "has qubit frequency bin",
    "has_anharmonicity_bin":       "has anharmonicity bin",
    "has_resonator_frequency_bin": "has resonator frequency bin",
    "has_kappa_bin":               "has kappa bin",
    "has_coupling_g_bin":          "has coupling g bin",
    "has_geometry_param":          "has geometry param",
}

# Quartile labels in ascending order of the binned value
_Q_LABELS = ["very_low", "low", "high", "very_high"]
_Q_LABELS_TEXT = ["very-low", "low", "high", "very-high"]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_um(s) -> float | None:
    """Parse a string like '310um' or '4700um' → float in µm."""
    if s is None:
        return None
    m = re.match(r"^(-?\d+\.?\d*)", str(s).strip())
    return float(m.group(1)) if m else None


def _quartile_bins(values: list[float]) -> tuple[np.ndarray, np.ndarray]:
    """Return (bin_edges, quartile_values) for the very_low/low/high/very_high scheme.

    bin_edges: [p25, p50, p75]  (3 edges → 4 bins)
    """
    arr = np.array([v for v in values if v is not None and not np.isnan(v)])
    edges = np.percentile(arr, [25, 50, 75])
    return edges, arr


def _assign_label(value: float, edges: np.ndarray) -> str:
    """Map a value to a very_low/low/high/very_high bin label."""
    if value <= edges[0]:
        return "very_low"
    if value <= edges[1]:
        return "low"
    if value <= edges[2]:
        return "high"
    return "very_high"


def _assign_label_text(value: float, edges: np.ndarray) -> str:
    lbl = _assign_label(value, edges)
    return lbl.replace("_", "-")


def _row(head_id: str, rel_id: str, tail_id: str,
         head_text: str, tail_text: str,
         head_type: str, tail_type: str,
         prov: str) -> dict:
    return dict(
        head_id=head_id,
        relation_id=rel_id,
        tail_id=tail_id,
        head_text=head_text,
        relation_text=RELATIONS[rel_id],
        tail_text=tail_text,
        head_type=head_type,
        tail_type=tail_type,
        source_domain=SOURCE_DOMAIN,
        provenance=prov,
        year="",
        doi="",
    )


def _geo_triple(dev_id: str, dev_text: str, param: str, value: float,
                edges: np.ndarray, prov: str) -> dict:
    """Emit a has_geometry_param triple, binned to quartile label."""
    lbl = _assign_label(value, edges)
    lbl_text = lbl.replace("_", "-")
    tail_id = f"bin:{param}_{lbl}"
    tail_text = f"{param.replace('_', ' ')} {lbl_text}"
    return _row(dev_id, "has_geometry_param", tail_id,
                dev_text, tail_text, "Device", "Bin", prov)


# ---------------------------------------------------------------------------
# Data acquisition
# ---------------------------------------------------------------------------

def _load_hf_config(cfg_key: str) -> list[dict]:
    """Load a HuggingFace config, cache as parquet, return list of row dicts."""
    cfg_name = _CONFIGS[cfg_key]
    cache_path = os.path.join(RAW, f"{cfg_key}.parquet")

    if os.path.exists(cache_path):
        print(f"[squadds] loading {cfg_key} from cache: {cache_path}")
        df = pd.read_parquet(cache_path)
        return df.to_dict("records")

    print(f"[squadds] downloading '{cfg_name}' from HuggingFace ...")
    from datasets import load_dataset
    ds = load_dataset(_HF_REPO, cfg_name)
    split = list(ds.keys())[0]
    rows = [dict(r) for r in ds[split]]

    # Serialize nested dicts/lists to JSON strings for parquet storage
    import json
    flat_rows = []
    for r in rows:
        fr = {}
        for k, v in r.items():
            if isinstance(v, (dict, list)):
                fr[k] = json.dumps(v, default=str)
            else:
                fr[k] = v
        flat_rows.append(fr)

    os.makedirs(RAW, exist_ok=True)
    pd.DataFrame(flat_rows).to_parquet(cache_path, index=False)
    print(f"[squadds]   cached {len(rows)} rows → {cache_path}")
    return rows


def _deserialize_rows(rows: list[dict]) -> list[dict]:
    """Restore nested dicts from JSON strings (after loading from parquet cache)."""
    import json
    out = []
    for r in rows:
        nr = {}
        for k, v in r.items():
            if isinstance(v, str):
                try:
                    nr[k] = json.loads(v)
                except (json.JSONDecodeError, ValueError):
                    nr[k] = v
            else:
                nr[k] = v
        out.append(nr)
    return out


def _load_config(cfg_key: str) -> list[dict]:
    rows = _load_hf_config(cfg_key)
    return _deserialize_rows(rows)

# ---------------------------------------------------------------------------
# Qubit (TransmonCross) builder
# ---------------------------------------------------------------------------

def _build_qubit(rows: list[dict]) -> list[dict]:
    """Build triples for TransmonCross qubit simulations.

    Derives qubit frequency and anharmonicity from cap-matrix + Josephson inductance.
    """
    print(f"[squadds] building qubit triples from {len(rows)} rows ...")

    # First pass: collect values for quartile computation
    f_q_vals, alpha_vals, c2c_vals, cross_l_vals, claw_l_vals = [], [], [], [], []

    for r in rows:
        sr = r.get("sim_results", {})
        d = r.get("design", {}).get("design_options", {})
        pads = d.get("connection_pads", {}).get("readout", {})

        c2g = sr.get("cross_to_ground", np.nan)  # fF
        c2c = sr.get("cross_to_claw", np.nan)    # fF
        C_sigma_F = (c2g + c2c) * 1e-15
        if C_sigma_F <= 0:
            f_q_vals.append(np.nan); alpha_vals.append(np.nan); c2c_vals.append(np.nan)
        else:
            EC_over_h = (_e ** 2) / (2 * C_sigma_F * _h)  # Hz
            f_q = (np.sqrt(8 * _EJ_over_h * EC_over_h) - EC_over_h) / 1e9  # GHz
            alpha = -EC_over_h / 1e6  # MHz (negative)
            f_q_vals.append(f_q)
            alpha_vals.append(alpha)
            c2c_vals.append(c2c)

        cross_l_vals.append(_parse_um(d.get("cross_length")))
        claw_l_vals.append(_parse_um(pads.get("claw_length")))

    # Quartile edges
    f_q_vals_clean = [v for v in f_q_vals if not np.isnan(v)]
    alpha_vals_clean = [v for v in alpha_vals if not np.isnan(v)]
    c2c_vals_clean = [v for v in c2c_vals if not np.isnan(v)]
    cross_l_vals_clean = [v for v in cross_l_vals if v is not None]
    claw_l_vals_clean = [v for v in claw_l_vals if v is not None]

    eq_fq = np.percentile(f_q_vals_clean, [25, 50, 75])
    eq_al = np.percentile(alpha_vals_clean, [25, 50, 75])
    eq_c2c = np.percentile(c2c_vals_clean, [25, 50, 75])
    eq_cl = np.percentile(cross_l_vals_clean, [25, 50, 75])
    eq_claw = np.percentile(claw_l_vals_clean, [25, 50, 75])

    print(f"  qubit freq (GHz) edges: {eq_fq}")
    print(f"  anharmonicity (MHz) edges: {eq_al}")
    print(f"  cross_to_claw (fF) edges: {eq_c2c}")
    print(f"  cross_length (um) edges: {eq_cl}")
    print(f"  claw_length (um) edges: {eq_claw}")

    # Component type tail
    ct_id = "class:componenttype/transmon"
    ct_text = "transmon"

    triples = []
    for i, r in enumerate(rows):
        dev_id = f"dev:transmon_cross_{i:04d}"
        dev_text = f"TransmonCross design {i:04d}"
        prov = f"squadds#qubit:{i}"

        sr = r.get("sim_results", {})
        d = r.get("design", {}).get("design_options", {})
        pads = d.get("connection_pads", {}).get("readout", {})

        # of_component_type
        triples.append(_row(dev_id, "of_component_type", ct_id,
                            dev_text, ct_text, "Device", "ComponentType", prov))

        # Qubit frequency
        fq = f_q_vals[i]
        if not np.isnan(fq):
            lbl = _assign_label(fq, eq_fq)
            lbl_t = lbl.replace("_", "-")
            triples.append(_row(dev_id, "has_qubit_frequency_bin",
                                f"bin:qubit_freq_{lbl}",
                                dev_text, f"qubit frequency {lbl_t}",
                                "Device", "Bin", prov))

        # Anharmonicity
        al = alpha_vals[i]
        if not np.isnan(al):
            lbl = _assign_label(al, eq_al)
            lbl_t = lbl.replace("_", "-")
            triples.append(_row(dev_id, "has_anharmonicity_bin",
                                f"bin:anharmonicity_{lbl}",
                                dev_text, f"anharmonicity {lbl_t}",
                                "Device", "Bin", prov))

        # Coupling capacitance (cross_to_claw) as proxy for coupling g
        c2c = c2c_vals[i]
        if not np.isnan(c2c):
            lbl = _assign_label(c2c, eq_c2c)
            lbl_t = lbl.replace("_", "-")
            triples.append(_row(dev_id, "has_coupling_g_bin",
                                f"bin:qubit_coupling_cap_{lbl}",
                                dev_text, f"qubit coupling capacitance {lbl_t}",
                                "Device", "Bin", prov))

        # Geometry: cross_length
        cl = cross_l_vals[i]
        if cl is not None:
            triples.append(_geo_triple(dev_id, dev_text, "cross_length", cl, eq_cl, prov))

        # Geometry: claw_length
        claw = claw_l_vals[i]
        if claw is not None:
            triples.append(_geo_triple(dev_id, dev_text, "claw_length", claw, eq_claw, prov))

    return triples


# ---------------------------------------------------------------------------
# Cavity (RouteMeander) builder
# ---------------------------------------------------------------------------

def _build_cavity(rows: list[dict]) -> list[dict]:
    """Build triples for RouteMeander cavity-claw eigenmode simulations."""
    print(f"[squadds] building cavity triples from {len(rows)} rows ...")

    f_vals, kappa_vals, tot_l_vals, coup_l_vals, claw_l_vals = [], [], [], [], []

    for r in rows:
        sr = r.get("sim_results", {})
        d = r.get("design", {}).get("design_options", {})
        cpw = d.get("cpw_opts", {})
        cplr = d.get("cplr_opts", {})
        claw_d = d.get("claw_opts", {})
        pads = claw_d.get("connection_pads", {}).get("readout", {})

        f_vals.append(sr.get("cavity_frequency", np.nan) / 1e9)  # GHz
        kappa_vals.append(sr.get("kappa", np.nan) / 1e3)          # kHz

        tot_l_vals.append(_parse_um(cpw.get("total_length")))
        coup_l_vals.append(_parse_um(cplr.get("coupling_length")))
        claw_l_vals.append(_parse_um(pads.get("claw_length")))

    f_clean = [v for v in f_vals if not np.isnan(v)]
    k_clean = [v for v in kappa_vals if not np.isnan(v)]
    tl_clean = [v for v in tot_l_vals if v is not None]
    cl_clean = [v for v in coup_l_vals if v is not None]
    claw_clean = [v for v in claw_l_vals if v is not None]

    eq_f = np.percentile(f_clean, [25, 50, 75])
    eq_k = np.percentile(k_clean, [25, 50, 75])
    eq_tl = np.percentile(tl_clean, [25, 50, 75])
    eq_cl = np.percentile(cl_clean, [25, 50, 75])
    eq_claw = np.percentile(claw_clean, [25, 50, 75])

    print(f"  resonator freq (GHz) edges: {eq_f}")
    print(f"  kappa (kHz) edges: {eq_k}")
    print(f"  total_length (um) edges: {eq_tl}")
    print(f"  coupling_length (um) edges: {eq_cl}")
    print(f"  claw_length (um) edges: {eq_claw}")

    ct_id = "class:componenttype/resonator"
    ct_text = "resonator"

    triples = []
    for i, r in enumerate(rows):
        dev_id = f"dev:cavity_claw_{i:04d}"
        dev_text = f"CavityClaw design {i:04d}"
        prov = f"squadds#cavity:{i}"

        d = r.get("design", {}).get("design_options", {})
        cpw = d.get("cpw_opts", {})
        cplr = d.get("cplr_opts", {})
        claw_d = d.get("claw_opts", {})
        pads = claw_d.get("connection_pads", {}).get("readout", {})

        # of_component_type
        triples.append(_row(dev_id, "of_component_type", ct_id,
                            dev_text, ct_text, "Device", "ComponentType", prov))

        # Resonator frequency
        fv = f_vals[i]
        if not np.isnan(fv):
            lbl = _assign_label(fv, eq_f)
            lbl_t = lbl.replace("_", "-")
            triples.append(_row(dev_id, "has_resonator_frequency_bin",
                                f"bin:resonator_freq_{lbl}",
                                dev_text, f"resonator frequency {lbl_t}",
                                "Device", "Bin", prov))

        # Kappa
        kv = kappa_vals[i]
        if not np.isnan(kv):
            lbl = _assign_label(kv, eq_k)
            lbl_t = lbl.replace("_", "-")
            triples.append(_row(dev_id, "has_kappa_bin",
                                f"bin:kappa_{lbl}",
                                dev_text, f"kappa {lbl_t}",
                                "Device", "Bin", prov))

        # Geometry: total_length
        tl = tot_l_vals[i]
        if tl is not None:
            triples.append(_geo_triple(dev_id, dev_text, "total_length", tl, eq_tl, prov))

        # Geometry: coupling_length
        cl = coup_l_vals[i]
        if cl is not None:
            triples.append(_geo_triple(dev_id, dev_text, "coupling_length", cl, eq_cl, prov))

        # Geometry: claw_length
        claw = claw_l_vals[i]
        if claw is not None:
            triples.append(_geo_triple(dev_id, dev_text, "claw_length", claw, eq_claw, prov))

    return triples


# ---------------------------------------------------------------------------
# Coupler builder (shared for NCap and CapN)
# ---------------------------------------------------------------------------

def _build_coupler(rows: list[dict], cfg_key: str) -> list[dict]:
    """Build triples for coupler cap-matrix simulations.

    cfg_key: 'ncap' or 'capn'
    """
    print(f"[squadds] building coupler ({cfg_key}) triples from {len(rows)} rows ...")

    t2b_vals, fc_vals, fl_vals, cg_vals = [], [], [], []

    for r in rows:
        sr = r.get("sim_results", {})
        d = r.get("design", {}).get("design_options", {})
        t2b_vals.append(sr.get("top_to_bottom", np.nan))       # fF
        fc_vals.append(_parse_um(d.get("finger_count")))        # integer
        fl_vals.append(_parse_um(d.get("finger_length")))       # µm
        cg_vals.append(_parse_um(d.get("cap_gap")))             # µm

    t2b_clean = [v for v in t2b_vals if not np.isnan(v)]
    fc_clean = [v for v in fc_vals if v is not None]
    fl_clean = [v for v in fl_vals if v is not None]
    cg_clean = [v for v in cg_vals if v is not None]

    eq_t2b = np.percentile(t2b_clean, [25, 50, 75])
    eq_fc = np.percentile(fc_clean, [25, 50, 75])
    eq_fl = np.percentile(fl_clean, [25, 50, 75])
    eq_cg = np.percentile(cg_clean, [25, 50, 75])

    print(f"  top_to_bottom (fF) edges: {eq_t2b}")
    print(f"  finger_count edges: {eq_fc}")
    print(f"  finger_length (um) edges: {eq_fl}")
    print(f"  cap_gap (um) edges: {eq_cg}")

    ct_id = "class:componenttype/coupler"
    ct_text = "coupler"

    # Device ID prefix per config key
    dev_prefix = {"ncap": "coupler_ncap", "capn": "coupler_capn"}[cfg_key]

    triples = []
    for i, r in enumerate(rows):
        dev_id = f"dev:{dev_prefix}_{i:04d}"
        dev_text = f"Coupler {cfg_key.upper()} design {i:04d}"
        prov = f"squadds#{cfg_key}:{i}"

        d = r.get("design", {}).get("design_options", {})

        # of_component_type
        triples.append(_row(dev_id, "of_component_type", ct_id,
                            dev_text, ct_text, "Device", "ComponentType", prov))

        # Coupling capacitance (top_to_bottom) as proxy for coupling g
        t2b = t2b_vals[i]
        if not np.isnan(t2b):
            lbl = _assign_label(t2b, eq_t2b)
            lbl_t = lbl.replace("_", "-")
            triples.append(_row(dev_id, "has_coupling_g_bin",
                                f"bin:coupler_coupling_cap_{lbl}",
                                dev_text, f"coupler coupling capacitance {lbl_t}",
                                "Device", "Bin", prov))

        # Geometry: finger_count
        fc = fc_vals[i]
        if fc is not None:
            triples.append(_geo_triple(dev_id, dev_text, "finger_count", fc, eq_fc, prov))

        # Geometry: finger_length
        fl = fl_vals[i]
        if fl is not None:
            triples.append(_geo_triple(dev_id, dev_text, "finger_length", fl, eq_fl, prov))

        # Geometry: cap_gap
        cg = cg_vals[i]
        if cg is not None:
            triples.append(_geo_triple(dev_id, dev_text, "cap_gap", cg, eq_cg, prov))

    return triples


# ---------------------------------------------------------------------------
# Main assembler
# ---------------------------------------------------------------------------

def harvest_squadds() -> None:
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(PROC, exist_ok=True)

    # Load all configs
    qubit_rows = _load_config("qubit")
    cavity_rows = _load_config("cavity")
    ncap_rows = _load_config("ncap")
    capn_rows = _load_config("capn")

    # Build triples
    all_triples: list[dict] = []
    all_triples += _build_qubit(qubit_rows)
    all_triples += _build_cavity(cavity_rows)
    all_triples += _build_coupler(ncap_rows, "ncap")
    all_triples += _build_coupler(capn_rows, "capn")

    assert all_triples, "No triples produced — check data loading."

    cols = [
        "head_id", "relation_id", "tail_id",
        "head_text", "relation_text", "tail_text",
        "head_type", "tail_type",
        "source_domain", "provenance", "year", "doi",
    ]
    df = pd.DataFrame(all_triples, columns=cols)

    # Drop fully-identical duplicate rows (should be 0, but defensive)
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    if len(df) < before:
        print(f"[squadds] dropped {before - len(df)} fully-identical rows")

    # Entities table
    heads = df[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = df[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = (pd.concat([heads, tails], ignore_index=True)
            .drop_duplicates(subset=["id"])
            .sort_values("id")
            .reset_index(drop=True))

    # Relations table
    rels = (df[["relation_id", "relation_text"]]
            .drop_duplicates(subset=["relation_id"])
            .sort_values("relation_id")
            .reset_index(drop=True))

    # Write outputs
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # Report
    print()
    print(f"[squadds] === OUTPUT SUMMARY ===")
    print(f"  triples:    {len(df):,}")
    print(f"  entities:   {len(ents):,}")
    print(f"  relations:  {len(rels)}")
    print(f"  by relation:\n{df['relation_id'].value_counts().to_string()}")
    print(f"  entity types:\n{ents['type'].value_counts().to_string()}")
    print(f"  by source (provenance prefix):")
    for pfx in ["squadds#qubit", "squadds#cavity", "squadds#ncap", "squadds#capn"]:
        n = df["provenance"].str.startswith(pfx).sum()
        print(f"    {pfx}: {n:,}")
    print(f"  year: 0% (no per-row year column)")
    print(f"  doi:  0% (per-row DOI not in HF dataset; paper DOI is arXiv:2312.13483)")


if __name__ == "__main__":
    harvest_squadds()
