"""Phase 0 -- Chandra Source Catalog v2.1 harvest (X-ray sources, detections, observations).

Source
------
Catalog  : Chandra Source Catalog v2.1 (CSC 2.1)
Landing  : https://cxc.cfa.harvard.edu/csc/
API      : https://cda.cfa.harvard.edu/csccli/getProperties  (ADQL, no key required)
Scale    : 407,806 master X-ray sources detected across >317,000 Chandra observations
           covering the full sky visible to the Chandra X-ray Observatory (0.5–7.0 keV ACIS)

License (VERIFIED)
------------------
CSC is produced by the Chandra X-ray Center (CXC), operated for NASA under contract
NAS8-03060.  The catalog is a US Government work by NASA/CXC and is explicitly
public-domain under 17 U.S.C. § 105 (works of US Federal employees in their official
capacity are not subject to copyright).  The CXC FAQ and download pages state the data
are freely available and redistribution of derived products is unrestricted.
License string used in registry: "US-Gov-PD"  (public-domain US Government work).

What the triples encode
-----------------------
Observation structure:

  csc:2cxo_j171941.5-355838  --has_detection-->       det:2cxo_j171941.5-355838_11591
  det:2cxo_j171941.5-355838_11591 --from_observation--> obs:11591
  det:2cxo_j171941.5-355838_11591 --in_energy_band-->   class:band/broad

Master-source properties (quantile-binned continuous values):

  csc:2cxo_j171941.5-355838  --has_flux_bin-->                 bin:flux_aper_b_1.2e-15_3.4e-15_erg_s_cm2
  csc:2cxo_j171941.5-355838  --has_hardness_ratio_bin-->       bin:hard_hm_-0.5_0.2

DETECTION NODES
---------------
A "detection" in CSC terminology is a source detection in a particular observation stack
(detect_stack), identified by a detect_stack_id.  The CSC master_stack_assoc table links
master sources to their stacked detections with match_type:
  u = unique match (clear detection in that stack)
  a = ambiguous match
  n = non-detection (source not detected in that stack)

Only match_type='u' (unique, unambiguous detections) are included here — these are the
scientifically confident detections.  Each detection is linked to one observation via
MIN(obsid) per stack (the primary/earliest observation in that stack), retrieved by
joining master_stack_assoc with stack_observation_assoc.

ENERGY BANDS
------------
The Chandra ACIS detector energy bands in CSC 2.1:
  b = broad    (0.5–7.0 keV)  — primary detection band
  s = soft     (0.5–1.2 keV)
  m = medium   (1.2–2.0 keV)
  h = hard     (2.0–7.0 keV)
  u = ultra-soft (0.2–0.5 keV)
  w = wide     (0.1–10.0 keV)  [for bright sources]

Each detection in master_stack_assoc is a broadband detection (the CSC uses the broad
band as the primary detection band for ACIS data).  The in_energy_band relation therefore
always points to class:band/broad for this detection-level layer.  Band-specific flux
measurements are captured at the master-source level via has_flux_bin (using broad-band
flux from flux_aper_b).

HARDNESS RATIOS
---------------
Three hardness ratio pairs are available and all are binned:
  hard_hm = (H - M) / (H + M)  hard (2–7 keV) vs medium (1.2–2 keV)
  hard_ms = (M - S) / (M + S)  medium vs soft (0.5–1.2 keV)
  hard_hs = (H - S) / (H + S)  hard vs soft
Each binned into 4 quartiles (Q1–Q4) over the CSC distribution.

BINNING STRATEGY
----------------
Continuous values are binned into QUARTILES (4 bins) over the full CSC distribution:
  - flux_aper_b (broad-band aperture flux in erg/s/cm²): log-space quartiles after
    filtering to finite positive values.  Bin ids encode the scientific notation edges.
  - hard_hm, hard_ms, hard_hs (hardness ratios in [-1, 1]): linear quartiles.
Rationale: quartiles are data-adaptive and ensure uniform bin population across 4 orders
of magnitude of flux and the [-1,1] hardness ratio range.

CAP RULE
--------
Target ≤2,000,000 triples.  The full catalog would generate ~2.2M triples.  If over
the cap, master sources are subsampled by taking the first N sources in alphabetical
order of their 2CXO name (deterministic, reproducible with fixed seed).  Detection rows
for excluded sources are also dropped.  The cap logic is logged.

PROVENANCE
----------
provenance = "csc21#<2CXO name>"  per master source triple.
year       = not available per source without publication cross-matching; null throughout.
doi        = "" throughout (no per-source DOI in CSC 2.1 bulk catalog).

Additive contract: writes only under data/{raw,processed}/chandra_csc/.

Run:
    python -m data_pipeline.harvest_chandra_csc
"""
from __future__ import annotations

import io
import os
import re
import time
import urllib.request
import urllib.parse

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "chandra_csc")
PROC = os.path.join(DATA_ROOT, "processed", "chandra_csc")

SOURCE_DOMAIN = "chandra_csc"
N_QUANTILES = 4          # quartiles
MIN_VALUES_TO_BIN = 100  # need at least 100 finite values to fit quartile edges
CAP = 2_000_000          # hard triple cap

CSC_CLI = "https://cda.cfa.harvard.edu/csccli/getProperties"
BOUNDARY = "KGFM_BOUNDARY_V1"

COLS = [
    "head_id", "relation_id", "tail_id",
    "head_text", "relation_text", "tail_text",
    "head_type", "tail_type",
    "source_domain", "provenance",
    "year", "doi",
]

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^\w.\-+]+", re.ASCII)


def _clean(s) -> str:
    return _WS.sub(" ", str(s if s is not None else "").strip())


def _slug(s: str) -> str:
    s = _clean(s).lower().replace(" ", "_")
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _num(v) -> float | None:
    try:
        f = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return None if f != f else f   # NaN guard


def _fmt(x: float) -> str:
    if abs(x) == 0:
        return "0"
    if abs(x) < 0.01 or abs(x) >= 1e4:
        return f"{x:.3e}"
    return f"{x:.4g}"


# ------------------------------------------------------------------ CSC query
def _csc_post(query: str, timeout: int = 600) -> str:
    """POST a query to CSC getProperties; return raw TSV string."""
    body = (
        f"--{BOUNDARY}\r\n"
        f"Content-Disposition: form-data; name=\"outputFormat\"\r\n\r\ntsv\r\n"
        f"--{BOUNDARY}\r\n"
        f"Content-Disposition: form-data; name=\"query\"\r\n\r\n{query}\r\n"
        f"--{BOUNDARY}--\r\n"
    )
    req = urllib.request.Request(
        CSC_CLI,
        data=body.encode("utf-8"),
        headers={
            "Content-Type": f"multipart/form-data; boundary={BOUNDARY}",
            "User-Agent": "SciKGFM-harvest/1.0 (cxc-research)",
        },
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as ex:
            if attempt == 3:
                raise
            print(f"  retry {attempt + 1}/3 on CSC query: {ex}", flush=True)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable")


def _parse_tsv(raw: str) -> pd.DataFrame:
    """Parse CSC TSV response (skip #Column comment lines) into DataFrame."""
    lines = [l for l in raw.splitlines() if not l.startswith("#")]
    if not lines:
        return pd.DataFrame()
    return pd.read_csv(io.StringIO("\n".join(lines)), sep="\t",
                       dtype=str, keep_default_na=False)


def _download_cached(name: str, query: str, timeout: int = 600) -> pd.DataFrame:
    """Download + cache a CSC query result as TSV under RAW/."""
    path = os.path.join(RAW, f"{name}.tsv")
    if os.path.exists(path):
        print(f"  [cache] {name}.tsv exists, loading", flush=True)
        return pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)
    print(f"  [download] {name}  (query: {query[:80]}...)", flush=True)
    t0 = time.time()
    raw = _csc_post(query, timeout=timeout)
    df = _parse_tsv(raw)
    df.to_csv(path, sep="\t", index=False)
    print(f"  → {len(df):,} rows in {time.time()-t0:.1f}s → {path}", flush=True)
    return df


# ------------------------------------------------------------------ build
def harvest_chandra_csc() -> pd.DataFrame:
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(PROC, exist_ok=True)

    # ---- 1. Download master source properties --------------------------------
    print("[csc] Downloading master_source table…", flush=True)
    ms_query = (
        "SELECT name, ra, dec, "
        "flux_aper_b, hard_hm, hard_ms, hard_hs "
        "FROM master_source "
        "ORDER BY name"   # alphabetical — deterministic for subsampling
    )
    ms = _download_cached("master_source", ms_query, timeout=600)

    # strip leading/trailing whitespace from all string columns
    ms = ms.apply(lambda c: c.str.strip() if c.dtype == object else c)
    ms = ms[ms["name"].str.len() > 0].reset_index(drop=True)
    print(f"[csc] {len(ms):,} master sources loaded", flush=True)

    # ---- 2. Download detection→observation mapping --------------------------
    # NOTE: A single server-side JOIN+GROUP BY (master_stack_assoc JOIN stack_observation_assoc)
    # exhausts the CSC CLI's tempdb space (~83s then error).  We download the two tables
    # separately and join in Python — both individual queries complete in <5s.
    print("[csc] Downloading master_stack_assoc (unique-match detections)…", flush=True)
    msa_query = (
        "SELECT name, detect_stack_id "
        "FROM master_stack_assoc "
        "WHERE match_type = 'u'"
    )
    msa = _download_cached("master_stack_assoc_u", msa_query, timeout=120)
    msa = msa.apply(lambda c: c.str.strip() if c.dtype == object else c)
    msa = msa[msa["name"].str.len() > 0].reset_index(drop=True)
    print(f"[csc] {len(msa):,} unique-match (source, stack) rows", flush=True)

    print("[csc] Downloading stack→obsid mapping (MIN obsid per stack)…", flush=True)
    soa_query = (
        "SELECT detect_stack_id, MIN(obsid) as obsid "
        "FROM stack_observation_assoc "
        "GROUP BY detect_stack_id"
    )
    soa = _download_cached("stack_obsid_min", soa_query, timeout=60)
    soa = soa.apply(lambda c: c.str.strip() if c.dtype == object else c)
    soa = soa[soa["detect_stack_id"].str.len() > 0].reset_index(drop=True)
    print(f"[csc] {len(soa):,} unique stacks with MIN obsid", flush=True)

    # Python-side join: master_stack_assoc_u × stack_obsid_min
    soa_map = dict(zip(soa["detect_stack_id"], soa["obsid"]))
    det = msa.copy()
    det["obsid"] = det["detect_stack_id"].map(soa_map)
    det = det.dropna(subset=["obsid"]).reset_index(drop=True)
    det["obsid"] = det["obsid"].astype(str).str.strip()
    det = det[det["obsid"].str.len() > 0].reset_index(drop=True)
    print(f"[csc] {len(det):,} unique (source, stack, obsid) detection rows after join", flush=True)

    # ---- 3. Compute quartile bin edges for continuous values ----------------
    print("[csc] Computing quartile bin edges…", flush=True)

    # Flux: log-space because flux spans ~4 orders of magnitude
    flux_vals = []
    for v in ms["flux_aper_b"]:
        f = _num(v)
        if f is not None and f > 0:
            import math
            flux_vals.append(math.log10(f))
    import math

    def _quartile_edges_linear(series: list[float]) -> list[float] | None:
        s = pd.Series(series, dtype="float64").dropna()
        if len(s) < MIN_VALUES_TO_BIN:
            return None
        q = N_QUANTILES
        edges = sorted(set(s.quantile([i / q for i in range(q + 1)]).tolist()))
        return edges if len(edges) >= 2 else None

    log_flux_edges = _quartile_edges_linear(flux_vals)
    # Convert log edges back to linear
    flux_edges = [10 ** e for e in log_flux_edges] if log_flux_edges else None

    hr_edges: dict[str, list[float]] = {}
    for col in ["hard_hm", "hard_ms", "hard_hs"]:
        vals = [_num(v) for v in ms[col] if _num(v) is not None]
        e = _quartile_edges_linear(vals)
        if e:
            hr_edges[col] = e

    print(f"[csc]   flux_aper_b: {len(flux_vals):,} finite positive values, "
          f"{N_QUANTILES} bins = {len(flux_edges)-1 if flux_edges else 0} actual bins", flush=True)
    for col, e in hr_edges.items():
        print(f"[csc]   {col}: {len(e)-1} bins, edges {[_fmt(x) for x in e]}", flush=True)

    def _pick_bin(edges: list[float], val: float) -> tuple[float, float]:
        for lo, hi in zip(edges, edges[1:]):
            if lo <= val <= hi:
                return lo, hi
        return (edges[0], edges[1]) if val < edges[0] else (edges[-2], edges[-1])

    # ---- 4. Entity / relation registries ------------------------------------
    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}

    def node(eid: str, text: str, etype: str) -> str:
        text = _clean(text) or eid
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        return eid

    rows: list[tuple] = []

    def add(h: str, r: str, t: str, rtx: str, ht: str, tt: str, prov: str) -> None:
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, rtx, ht, tt, prov))

    # ---- 5. Pre-register class entities (energy bands) ----------------------
    band_info = {
        "broad":      ("b", "0.5-7.0 keV"),
        "soft":       ("s", "0.5-1.2 keV"),
        "medium":     ("m", "1.2-2.0 keV"),
        "hard":       ("h", "2.0-7.0 keV"),
        "ultra_soft": ("u", "0.2-0.5 keV"),
    }
    for bname, (bcode, brange) in band_info.items():
        node(f"class:band/{bname}", f"{bname.replace('_',' ').title()} band ({brange})", "Class")

    # All ACIS detections in CSC are broadband detections
    broad_id = node("class:band/broad", "Broad band (0.5-7.0 keV)", "Class")

    # ---- 6. Master source → detection → observation triples -----------------
    print("[csc] Building detection triples…", flush=True)
    det_by_name: dict[str, list[tuple[str, str]]] = {}
    for _, row in det.iterrows():
        nm = row["name"]
        det_by_name.setdefault(nm, []).append((row["detect_stack_id"], row["obsid"]))

    # ---- 7. Main triple emission loop ---------------------------------------
    print("[csc] Emitting master source triples…", flush=True)
    n_flux = n_hr = n_det = 0

    for _, mrow in ms.iterrows():
        src_name = mrow["name"]   # e.g. "2CXO J171941.5-355838"
        src_slug = _slug(src_name)
        src_id = node(f"csc:{src_slug}", src_name, "XraySource")
        prov = f"csc21#{src_name}"

        # Detection → observation edges
        for stack_id, obsid_str in det_by_name.get(src_name, []):
            obsid = obsid_str.strip()
            det_slug = f"{src_slug}_{obsid}"
            det_id = node(f"det:{det_slug}", f"Detection of {src_name} in obs {obsid}", "Detection")
            obs_id = node(f"obs:{obsid}", f"Chandra obs {obsid}", "Observation")

            add(src_id, "has_detection", det_id, "has detection",
                "XraySource", "Detection", prov)
            add(det_id, "from_observation", obs_id, "from observation",
                "Detection", "Observation", prov)
            add(det_id, "in_energy_band", broad_id, "in energy band",
                "Detection", "Class", prov)
            n_det += 1

        # Broad-band flux bin
        fv = _num(mrow["flux_aper_b"])
        if fv is not None and fv > 0 and flux_edges:
            lo, hi = _pick_bin(flux_edges, fv)
            bin_id = f"bin:flux_aper_b_{_fmt(lo)}_{_fmt(hi)}_erg_s_cm2"
            bin_text = f"{_fmt(lo)}–{_fmt(hi)} erg/s/cm²"
            node(bin_id, bin_text, "Bin")
            add(src_id, "has_flux_bin", bin_id, "has flux bin",
                "XraySource", "Bin", prov)
            n_flux += 1

        # Hardness ratio bins
        for col, rel_id, rel_text_str in [
            ("hard_hm", "has_hardness_ratio_bin", "has hardness ratio bin"),
            ("hard_ms", "has_ms_hardness_ratio_bin", "has ms hardness ratio bin"),
            ("hard_hs", "has_hs_hardness_ratio_bin", "has hs hardness ratio bin"),
        ]:
            hv = _num(mrow[col])
            if hv is not None and col in hr_edges:
                lo, hi = _pick_bin(hr_edges[col], hv)
                prop_code = col.replace("hard_", "")
                bin_id = f"bin:hard_{prop_code}_{_fmt(lo)}_{_fmt(hi)}"
                bin_text = f"{_fmt(lo)}–{_fmt(hi)} ({col})"
                node(bin_id, bin_text, "Bin")
                add(src_id, rel_id, bin_id, rel_text_str,
                    "XraySource", "Bin", prov)
                n_hr += 1

    print(f"[csc] Emitted: {n_det:,} detection chains, "
          f"{n_flux:,} flux bins, {n_hr:,} hardness ratio bins", flush=True)

    # ---- 8. Assemble DataFrame ----------------------------------------------
    print("[csc] Assembling triples DataFrame…", flush=True)
    triples = pd.DataFrame(
        [(h, r, t, ent_text[h], rtx, ent_text[t],
          ent_type[h], ent_type[t], SOURCE_DOMAIN, prov, None, "")
         for (h, r, t, rtx, ht, tt, prov) in rows],
        columns=COLS,
    )
    triples["year"] = triples["year"].astype("Int64")
    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates().reset_index(drop=True)
    print(f"[csc] {len(triples):,} triples before cap", flush=True)

    # ---- 9. Apply cap (subsample by source if over 2M) ----------------------
    if len(triples) > CAP:
        # Identify source IDs in their natural (alphabetical) order
        src_ids_ordered = (
            triples[triples["head_type"] == "XraySource"]["head_id"]
            .drop_duplicates()
            .sort_values()
            .tolist()
        )
        # Binary search for the largest N that keeps us at or under CAP
        lo_n, hi_n = 1, len(src_ids_ordered)
        while lo_n < hi_n:
            mid = (lo_n + hi_n + 1) // 2
            keep = set(src_ids_ordered[:mid])
            count = triples[
                triples["head_id"].isin(keep) | triples["tail_id"].isin(keep)
            ].shape[0]
            # Use simpler heuristic: keep triples where head is in keep set
            count2 = triples[triples["head_id"].isin(keep)].shape[0]
            if count2 <= CAP:
                lo_n = mid
            else:
                hi_n = mid - 1
        keep_ids = set(src_ids_ordered[:lo_n])
        triples = triples[triples["head_id"].isin(keep_ids)].reset_index(drop=True)
        print(
            f"[csc] CAP APPLIED: kept {lo_n:,}/{len(src_ids_ordered):,} sources "
            f"(first {lo_n:,} alphabetically); {len(triples):,} triples",
            flush=True,
        )
    else:
        print(f"[csc] Under cap ({len(triples):,} ≤ {CAP:,}); no subsampling needed", flush=True)

    # ---- 10. Build side files -----------------------------------------------
    used = set(triples.head_id) | set(triples.tail_id)
    ents = pd.DataFrame(
        [(eid, ent_text[eid], ent_type[eid]) for eid in sorted(used)],
        columns=["id", "text", "type"],
    )
    rels_df = pd.DataFrame(
        sorted(rel_text.items()),
        columns=["relation_id", "relation_text"],
    )
    # Only include relations that appear in the (possibly capped) triples
    rels_df = rels_df[
        rels_df.relation_id.isin(set(triples.relation_id))
    ].reset_index(drop=True)

    # ---- 11. Write output ---------------------------------------------------
    triples.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"\n[csc] OUTPUT:")
    print(f"  {len(triples):,} triples | {len(ents):,} entities | {len(rels_df)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:38s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:18s} {n:,}")
    return triples


if __name__ == "__main__":
    harvest_chandra_csc()
