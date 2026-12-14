"""Phase 0 harvest -- Khazana polymer dataset (id="khazana").

Source
------
Huan, Mannodi-Kanakkithodi, Kim, Sharma, Pilania, Ramprasad,
"A polymer dataset for accelerated property prediction and design",
Scientific Data 3, 160012 (2016).  DOI 10.1038/sdata.2016.12.

Canonical data record: Dryad Digital Repository, DOI 10.5061/dryad.5ht3n
(license CC0 1.0, verified from the Dryad API `license` field ->
https://spdx.org/licenses/CC0-1.0.html).  The dataset is 1,073 polymers /
related crystalline materials, each with a first-principles-optimized structure
plus DFT-computed properties, distributed as one CIF per material inside
`Polymer-CIF.tgz`.

Download provenance for THIS build
----------------------------------
At harvest time the Dryad file-download endpoint was gated behind an Anubis
JavaScript proof-of-work bot-wall (and the Dryad API `/download` returned 401
"must have current bearer token"); the equivalent Materials Data Facility copy
(khazana_polymer_v1.1) requires an authenticated login.  The identical dataset is also
served, un-walled, from the authors' own Khazana repository (the home named in
the paper's abstract, moved from khazana.uconn.edu to khazana.gatech.edu):

    https://khazana.gatech.edu/download/2016_SD_Huan/PLMDB_03102016.zip

"2016_SD_Huan" = Scientific Data 2016, Huan; "PLMDB" = polymer database.
The zip expands to `polymer_scientific_data_confirmed/0001.cif .. 1073.cif`
(same folder name and per-material CIF layout MDF indexes for this dataset;
CIF 0001 label "cellulose", formula C6H10O5, etc.).  The Khazana TLS chain does
not validate in this environment, so the fetch uses an unverified SSL context;
the payload was manually confirmed to be a 2.05 MB zip of 1,073 CIFs.

`doi` / `year` are set to the Dryad data DOI and the 2016 publication year
(both real); per-row `provenance` records the source CIF (`khazana#0001`).

Properties (from CIF comment lines, present for all 1,073 materials)
-------------------------------------------------------------------
    # Label:                          polymer/material name (head_text)
    _chemical_formula_structural       repeat-unit (formula-unit) stoichiometry
    # Band_gap_at_the_GGA_level_(eV)   GGA-PBE band gap
    # Band_gap_at_the_HSE06_level_(eV) HSE06 hybrid band gap
    # Dielectric_constant_total        total (electronic+ionic) dielectric const.
    # Atomization_energy_(eV/atom)     atomization energy per atom

NOTE the source carries NO SMILES.  The task's `mol:<smiles>` repeat-unit
convention cannot be honoured without fabricating structures, so the repeat unit
is keyed on the in-source repeat-unit formula (`_chemical_formula_structural`),
which for these entries IS the monomer stoichiometry (CIF 0001 -> C6H10O5, the
cellulose repeat unit).  mol: id = element-boundary-marked slug of that formula.

KG schema  (exactly the four requested relations)
-------------------------------------------------
    (Polymer)-[has_repeat_unit]->(Molecule)             repeat-unit formula
    (Polymer)-[has_bandgap_bin]->(Bin)                  GGA *and* HSE06
    (Polymer)-[has_dielectric_constant_bin]->(Bin)      total dielectric const.
    (Polymer)-[has_atomization_energy_bin]->(Bin)       atomization energy

Binning (the harvest conventions sec.3): each continuous property is split into QUARTILES
computed over this KG's own distribution, labelled very-low / low / high /
very-high.  GGA and HSE06 gaps share the single relation `has_bandgap_bin`; the
DFT level is carried by the value (bin) node, not baked into the relation id
(`bin:band_gap_gga_*` vs `bin:band_gap_hse06_*`), so the relation vocabulary
stays clean while the method is preserved.

Outputs (only touches data/{raw,processed}/khazana/):
    data/processed/khazana/triples.parquet   (12 cols)
    data/processed/khazana/entities.tsv      (id, text, type)
    data/processed/khazana/relations.tsv     (relation_id, relation_text)

Run:
    python data_pipeline/harvest_khazana.py
"""
from __future__ import annotations

import glob
import os
import re
import ssl
import zipfile

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths / constants
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed", "khazana")
RAW = os.path.join(DATA_ROOT, "raw", "khazana")

_ZIP = os.path.join(RAW, "PLMDB_03102016.zip")
_CIFDIR = os.path.join(RAW, "polymer_scientific_data_confirmed")
_URL = "https://khazana.gatech.edu/download/2016_SD_Huan/PLMDB_03102016.zip"

SOURCE_DOMAIN = "khazana"
DRYAD_DOI = "10.5061/dryad.5ht3n"
YEAR = 2016

_RELATIONS = {
    "has_repeat_unit": "has repeat unit",
    "has_bandgap_bin": "has bandgap bin",
    "has_dielectric_constant_bin": "has dielectric constant bin",
    "has_atomization_energy_bin": "has atomization energy bin",
}

# property key in CIF comment -> (relation, bin-id stem, human label, unit)
_QUARTILE_LABELS = ["very-low", "low", "high", "very-high"]
_QUARTILE_SLUGS = ["very_low", "low", "high", "very_high"]


# ---------------------------------------------------------------------------
# Raw acquisition (cached; reused on retry)
# ---------------------------------------------------------------------------
def _ensure_cifs() -> list[str]:
    files = sorted(glob.glob(os.path.join(_CIFDIR, "*.cif")))
    if files:
        return files
    if not os.path.exists(_ZIP):
        import urllib.request

        os.makedirs(RAW, exist_ok=True)
        print(f"[khazana] downloading {_URL}")
        # Khazana's TLS chain does not validate in this environment; the payload
        # is a public CC0 dataset and was verified to be a 1,073-CIF zip.
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with urllib.request.urlopen(_URL, context=ctx) as r, open(_ZIP, "wb") as f:
            f.write(r.read())
    print(f"[khazana] extracting CIFs from {_ZIP}")
    with zipfile.ZipFile(_ZIP) as z:
        for m in z.namelist():
            if m.startswith("polymer_scientific_data_confirmed/") and m.endswith(".cif"):
                z.extract(m, RAW)
    return sorted(glob.glob(os.path.join(_CIFDIR, "*.cif")))


# ---------------------------------------------------------------------------
# CIF parsing
# ---------------------------------------------------------------------------
def _grab_float(txt: str, key: str) -> float | None:
    # matches both "# Band_gap_at_the_GGA_level_(eV): 3.0" and "..._eV: 3.0"
    m = re.search(r"#\s*" + re.escape(key) + r"[^:]*:\s*([-+0-9.Ee]+)", txt)
    return float(m.group(1)) if m else None


def _grab_str(txt: str, key: str) -> str | None:
    m = re.search(r"#\s*" + re.escape(key) + r"\s*:\s*(.+)", txt)
    return m.group(1).strip() if m else None


def _formula_slug(formula: str) -> str:
    """Element-boundary-marked slug so `BaUO3` and `BAuO3` do not collide."""
    marked = "".join(("_" + c) if c.isupper() else c for c in formula.strip())
    s = re.sub(r"[^a-z0-9]+", "_", marked.lower()).strip("_")
    return s


def _parse(files: list[str]) -> pd.DataFrame:
    recs = []
    for f in files:
        cifnum = os.path.splitext(os.path.basename(f))[0]  # "0001"
        t = open(f).read()
        label = _grab_str(t, "Label")
        mf = re.search(r"_chemical_formula_structural\s+(\S+)", t)
        recs.append(dict(
            cifnum=cifnum,
            label=(label or f"polymer {cifnum}").strip(),
            formula=(mf.group(1) if mf else None),
            gga=_grab_float(t, "Band_gap_at_the_GGA_level"),
            hse06=_grab_float(t, "Band_gap_at_the_HSE06_level"),
            diel=_grab_float(t, "Dielectric_constant_total"),
            ae=_grab_float(t, "Atomization_energy"),
        ))
    return pd.DataFrame(recs)


# ---------------------------------------------------------------------------
# Quartile binning
# ---------------------------------------------------------------------------
def _quartile_edges(vals: pd.Series) -> list[float]:
    v = vals.dropna().astype(float)
    return [float(v.min()), float(np.percentile(v, 25)),
            float(np.percentile(v, 50)), float(np.percentile(v, 75)),
            float(v.max())]


def _quartile_index(x: float, edges: list[float]) -> int:
    # 4 quartiles; the top bin is closed on the right (max inclusive)
    for i in range(4):
        lo, hi = edges[i], edges[i + 1]
        if (lo <= x < hi) or (i == 3 and x <= hi):
            return i
    return 3


def _bin_node(stem: str, label: str, unit: str, qi: int,
              edges: list[float]) -> tuple[str, str]:
    lo, hi = edges[qi], edges[qi + 1]
    bid = f"bin:{stem}_{_QUARTILE_SLUGS[qi]}"
    u = f" {unit}" if unit else ""
    txt = f"{label} {_QUARTILE_LABELS[qi]} ({lo:.2f} to {hi:.2f}{u})"
    return bid, txt


# ---------------------------------------------------------------------------
# Main harvester
# ---------------------------------------------------------------------------
def harvest_khazana() -> None:
    files = _ensure_cifs()
    df = _parse(files)
    assert len(df) == 1073, f"expected 1073 CIFs, parsed {len(df)}"
    for c in ["gga", "hse06", "diel", "ae", "formula"]:
        assert df[c].notna().all(), f"missing {c} for some materials"

    edges = {
        "band_gap_gga": (_quartile_edges(df.gga), "GGA band gap", "eV"),
        "band_gap_hse06": (_quartile_edges(df.hse06), "HSE06 band gap", "eV"),
        "dielectric_constant_total": (_quartile_edges(df.diel),
                                      "total dielectric constant", ""),
        "atomization_energy": (_quartile_edges(df.ae),
                               "atomization energy", "eV/atom"),
    }

    rows = []

    def add(h_id, h_txt, h_ty, rid, t_id, t_txt, t_ty, prov):
        rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=h_txt, relation_text=_RELATIONS[rid], tail_text=t_txt,
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov,
            year=YEAR, doi=DRYAD_DOI,
        ))

    for r in df.itertuples(index=False):
        pid = f"polymer:{r.cifnum}"
        prov = f"khazana#{r.cifnum}"

        # -- has_repeat_unit -> Molecule (repeat-unit formula) ------------------
        add(pid, r.label, "Polymer", "has_repeat_unit",
            f"mol:{_formula_slug(r.formula)}", r.formula, "Molecule", prov)

        # -- has_bandgap_bin -> Bin  (GGA and HSE06; DFT level in the node) -----
        e, lab, unit = edges["band_gap_gga"]
        bid, btxt = _bin_node("band_gap_gga", lab, unit, _quartile_index(r.gga, e), e)
        add(pid, r.label, "Polymer", "has_bandgap_bin", bid, btxt, "Bin", prov)

        e, lab, unit = edges["band_gap_hse06"]
        bid, btxt = _bin_node("band_gap_hse06", lab, unit, _quartile_index(r.hse06, e), e)
        add(pid, r.label, "Polymer", "has_bandgap_bin", bid, btxt, "Bin", prov)

        # -- has_dielectric_constant_bin -> Bin (total) -------------------------
        e, lab, unit = edges["dielectric_constant_total"]
        bid, btxt = _bin_node("dielectric_constant_total", lab, unit,
                              _quartile_index(r.diel, e), e)
        add(pid, r.label, "Polymer", "has_dielectric_constant_bin", bid, btxt, "Bin", prov)

        # -- has_atomization_energy_bin -> Bin ----------------------------------
        e, lab, unit = edges["atomization_energy"]
        bid, btxt = _bin_node("atomization_energy", lab, unit,
                              _quartile_index(r.ae, e), e)
        add(pid, r.label, "Polymer", "has_atomization_energy_bin", bid, btxt, "Bin", prov)

    out = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi",
    ])
    # Distinct records asserting the same (h,r,t) are collapsed to one row.
    out = out.drop_duplicates().reset_index(drop=True)
    assert (out.head_id != out.tail_id).all(), "unexpected self-loop"

    # -- entities.tsv (id must carry exactly one text/type) ---------------------
    ent = {}
    for _id, _txt, _ty in pd.concat([
        out[["head_id", "head_text", "head_type"]].rename(
            columns={"head_id": "id", "head_text": "text", "head_type": "type"}),
        out[["tail_id", "tail_text", "tail_type"]].rename(
            columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}),
    ]).itertuples(index=False):
        prev = ent.get(_id)
        if prev is None:
            ent[_id] = (_txt, _ty)
        elif prev != (_txt, _ty):
            raise AssertionError(f"id collision {_id}: {prev} vs {(_txt, _ty)}")
    ents = pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                        columns=["id", "text", "type"]).sort_values("id")

    rels = pd.DataFrame(
        [(r, _RELATIONS[r]) for r in _RELATIONS if r in set(out.relation_id)],
        columns=["relation_id", "relation_text"])

    os.makedirs(PROC, exist_ok=True)
    out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[khazana] triples={len(out)} entities={len(ents)} relations={len(rels)}")
    print(f"  by relation: {out['relation_id'].value_counts().to_dict()}")
    print(f"  entity types: {ents['type'].value_counts().to_dict()}")
    for prop, (e, lab, unit) in edges.items():
        print(f"  quartile edges {prop}: {[round(x,3) for x in e]} {unit}")


if __name__ == "__main__":
    harvest_khazana()
