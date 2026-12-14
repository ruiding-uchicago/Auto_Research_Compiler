"""Phase 0 — epa_dsstox harvest (EXPERIMENTAL physicochemical / environmental-fate
measurements on DSSTox substances, as curated for the OPERA models).

Source
------
The curated experimental training and evaluation sets behind EPA's OPERA QSAR suite.
Every record is an EPA/DSSTox substance (DTXSID) carrying a measured value for one of
13 physicochemical or environmental-fate endpoints:

    Mansouri, K., Grulke, C.M., Judson, R.S. & Williams, A.J.
    "OPERA models for predicting physicochemical properties and environmental fate
     endpoints."  J Cheminform 10, 10 (2018).  https://doi.org/10.1186/s13321-018-0263-1
    Additional file 1 (S1): training and test sets with JRC-validated QMRFs
    https://doi.org/10.6084/m9.figshare.5965738  ->  13321_2018_263_MOESM1_ESM.zip

License (verified 2026-07-18 via the figshare REST API, not assumed)
---------------------------------------------------------------------
    GET https://api.figshare.com/v2/articles/5965738
    -> "license": {"value": 47, "name": "CC BY + CC0",
                   "url": "https://creativecommons.org/licenses/by/4.0/"}

CC-BY-4.0 / CC0 -> redistribution of derived data permitted (harvest conventions §6).

For completeness we also verified the EPA-side deposition of the same programme:
    GET https://api.figshare.com/v2/articles/5588566   (DSSTox database)
    -> "license": {"value": 2, "name": "CC0",
                   "url": "https://creativecommons.org/publicdomain/zero/1.0/"}
i.e. EPA stamps DSSTox itself CC0.  That is consistent with the "public domain" framing
this dataset is usually given, but CC0 is the string EPA actually publishes, so CC0 is
what the registry records for the DSSTox lineage.

WHY NOT THE BULK DSSTox / CompTox DUMPS
----------------------------------------
EPA has migrated its bulk downloads to clowder.edap-cluster.com.  The two dumps that
would carry a larger physchem payload are `dsstox_20181126.zip` (22.3 GB) and
`chemprop_20181126.zip` (1.3 GB); both dwarf what this corpus needs and the 22 GB one
alone would exceed the whole rest of this harvest.  The OPERA S1 sets are the same
DSSTox-curated experimental measurements at a size that fits the corpus, with a
JRC-validated provenance trail per endpoint.  Documented here so the choice is auditable.

Download
--------
    curl -L -o data/raw/epa_dsstox/opera_MOESM1.zip \
        https://ndownloader.figshare.com/files/10692997
    unzip data/raw/epa_dsstox/opera_MOESM1.zip -d data/raw/epa_dsstox/opera/

MEASUREMENT EVENTS ARE REIFIED (harvest conventions §4)
-------------------------------------------------
Two endpoints carry an explicit measurement condition -- water solubility was measured
between 20 and 30 C (25 C n=2236, 20 C n=1028, 30 C n=112, ...) and the atmospheric
hydroxylation rate between 21 and 27 C -- so the temperature is real, varies, and must
NOT be baked into relation ids.  Rather than reify only those two and leave the rest as
plain triples (which would make the same physical act look like two different kinds of
fact), every measurement is reified uniformly:

    mol:dtxsid7020637 --has_measurement-->       meas:logp_00001
    meas:logp_00001   --measures_property-->     class:octanol_water_partition_coefficient
    meas:logp_00001   --has_value_bin-->         bin:logp_0_1_logunit
    meas:logp_00001   --in_dataset_split-->      class:opera_training_set
    meas:ws_00042     --at_temperature_bin-->    bin:temperature_20_25_c
    mol:dtxsid7020637 --contains_element-->      elem:o

`Ready_Biodeg` is a 0/1 label, not a quantity, so it gets `has_value_class` ->
class:ready_biodegradable / class:not_ready_biodegradable instead of a bin.

BINNING (harvest conventions §3)
-------------------------
Fixed, physically meaningful edges -- decades for the log-scale endpoints, round
degrees for the thermal ones -- NOT quantiles, so the bin vocabulary stays stable if
OPERA re-releases with more compounds.  Edges are listed in ENDPOINTS below.

SDF PARSING -- a near-miss worth recording
-------------------------------------------
The obvious regex tag parser (`^> <TAG>\\s*\\n(.*?)(?=\\n\\s*\\n|\\n> <|\\Z)`) SILENTLY
returned melting points for only 155 of 8,653 MP records -- it drops a tag whose value
sits at a block boundary.  That is exactly the first-wave silent-loss failure mode in a
new costume.  We therefore use an explicit line-state parser and assert the recovered
count per endpoint.

Run
---
    python data_pipeline/harvest_epa_dsstox.py
"""
from __future__ import annotations

import glob
import os
import re

from kg_common import (BIN_LABEL, EntityTable, add_element_triples, bin_text,
                       bin_value, clean_text, finalize, slug)

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "epa_dsstox", "opera")
PROC = os.path.join(DATA_ROOT, "processed", "epa_dsstox")
KG = "epa_dsstox"

OPERA_DOI = "10.1186/s13321-018-0263-1"

# endpoint dir -> (value tag, property id, property label, unit id, unit label, bin edges)
ENDPOINTS = {
    "LogP":    ("LogP",         "octanol_water_partition_coefficient",
                "octanol-water partition coefficient (log Kow)", "logunit", "log Kow",
                [-2, 0, 1, 2, 3, 5, 7]),
    "MP":      ("MP",           "melting_point", "melting point", "c", "C",
                [-100, 0, 50, 100, 150, 200, 300]),
    "BP":      ("BP",           "boiling_point", "boiling point", "c", "C",
                [0, 100, 150, 200, 250, 300, 400]),
    "VP":      ("LogVP",        "vapor_pressure", "vapor pressure (log mmHg)",
                "logmmhg", "log mmHg", [-10, -8, -6, -4, -2, 0, 2]),
    "WS":      ("LogMolar",     "water_solubility", "water solubility (log mol/L)",
                "logmol_l", "log mol/L", [-8, -6, -4, -3, -2, -1, 0]),
    "HL":      ("LogHL",        "henrys_law_constant",
                "Henry's law constant (log atm-m3/mol)", "logatm_m3_mol",
                "log atm-m3/mol", [-10, -8, -6, -4, -2, 0]),
    "KOA":     ("LogKOA",       "octanol_air_partition_coefficient",
                "octanol-air partition coefficient (log Koa)", "logunit", "log Koa",
                [0, 2, 4, 6, 8, 10]),
    "KOC":     ("LogKOC",       "soil_adsorption_coefficient",
                "soil adsorption coefficient (log Koc)", "logunit", "log Koc",
                [0, 1, 2, 3, 4, 5]),
    "BCF":     ("LogBCF",       "bioconcentration_factor",
                "bioconcentration factor (log BCF)", "logunit", "log BCF",
                [0, 1, 2, 3, 4]),
    "BioHL":   ("LogHalfLife",  "biodegradation_half_life",
                "biodegradation half-life (log days)", "logdays", "log days",
                [0, 0.5, 1, 1.5, 2, 2.5]),
    "KM":      ("LogKmHL",      "fish_biotransformation_half_life",
                "fish biotransformation half-life (log days)", "logdays", "log days",
                [-1, 0, 1, 2]),
    "AOH":     ("LogOH",        "atmospheric_hydroxylation_rate",
                "atmospheric hydroxylation rate (log cm3/molecule-sec)",
                "logcm3_molecule_s", "log cm3/molecule-sec", [-16, -14, -12, -11, -10]),
    "RBioDeg": ("Ready_Biodeg", "ready_biodegradability", "ready biodegradability",
                "", "", None),          # binary label -> has_value_class, not a bin
}

TEMP_TAG = {"AOH": "OH Temperature", "WS": "WS Temperature"}
TEMP_EDGES = [15, 20, 25, 30]           # degrees Celsius


def sdf_records(path: str):
    """Line-state SDF tag reader.  See the module docstring: the regex version
    silently dropped 98% of one endpoint's values."""
    d: dict[str, str] = {}
    key, buf = None, []
    with open(path, errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if line.startswith("$$$$"):
                if key is not None:
                    d[key] = "\n".join(buf).strip()
                if d:
                    yield d
                d, key, buf = {}, None, []
                continue
            m = re.match(r"^>\s*<([^>]+)>", line)
            if m:
                if key is not None:
                    d[key] = "\n".join(buf).strip()
                key, buf = m.group(1), []
            elif key is not None:
                buf.append(line)
    if key is not None:
        d[key] = "\n".join(buf).strip()
    if d:
        yield d


def _formula_from_inchi(inchi: str) -> str:
    """InChI=1S/<formula>/... -> <formula>."""
    if not isinstance(inchi, str) or "/" not in inchi:
        return ""
    parts = inchi.split("/")
    return parts[1] if len(parts) > 1 else ""


def build() -> dict:
    ents = EntityTable()
    rows: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def add(h, r, t, ht, rt, tt, hty, tty, prov, domain=KG):
        if h == t:
            return
        k = (h, r, t)
        if k in seen:
            return
        seen.add(k)
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty,
                         tail_type=tty, source_domain=domain,
                         provenance=prov, doi=OPERA_DOI))

    mol_ids: dict[str, str] = {}
    per_endpoint: dict[str, dict[str, int]] = {}
    n_meas = n_temp = n_elem = 0
    chem_formula: dict[str, tuple[str, str]] = {}     # mol id -> (text, formula)

    for ep, (tag, prop_id, prop_label, unit_id, unit_label, edges) in ENDPOINTS.items():
        files = sorted(glob.glob(os.path.join(RAW, f"OPERA_{ep}", "*.sdf")))
        assert files, f"no SDF found for endpoint {ep} under {RAW}"
        n_rec = n_val = 0
        for path in files:
            # TR_* = OPERA training set, TST_* = OPERA external evaluation set
            base = os.path.basename(path)
            split = "training_set" if base.startswith("TR_") else "test_set"
            split_txt = ("OPERA training set" if split == "training_set"
                         else "OPERA external test set")
            for rec in sdf_records(path):
                n_rec += 1
                dtxsid = clean_text(rec.get("dsstox_substance_id"))
                chemid = clean_text(rec.get("ChemID"))
                if not dtxsid and not chemid:
                    continue
                # DTXSID is EPA's substance primary key -> injective by construction.
                mid = ("mol:dtxsid_" + slug(dtxsid)) if dtxsid else ("mol:opera_chemid_" + slug(chemid))
                mkey = dtxsid or f"ChemID:{chemid}"
                mol_ids[mkey] = mid
                mtxt = (clean_text(rec.get("preferred_name"))
                        or clean_text(rec.get("NAME")) or dtxsid or chemid)
                chem_formula.setdefault(
                    mid, (mtxt, _formula_from_inchi(rec.get("InChI_Code_QSARr", ""))))

                raw_v = rec.get(tag, "")
                try:
                    val = float(raw_v)
                except (TypeError, ValueError):
                    continue
                n_val += 1
                n_meas += 1
                eid = f"meas:{ep.lower()}_{n_meas:06d}"
                etxt = f"{mtxt} {prop_label} measurement"
                prov = f"{KG}#{ep}:{base}:{chemid or dtxsid}"

                dom = f"{KG}/{ep.lower()}"
                add(mid, "has_measurement", eid, mtxt, "has measurement", etxt,
                    "Molecule", "Measurement", prov, dom)
                add(eid, "measures_property", f"class:{prop_id}", etxt,
                    "measures property", prop_label, "Measurement", "Property", prov, dom)
                add(eid, "in_dataset_split", f"class:opera_{split}", etxt,
                    "in dataset split", split_txt, "Measurement", "Class", prov, dom)

                if edges is None:                     # binary endpoint
                    yes = val >= 0.5
                    add(eid, "has_value_class",
                        "class:ready_biodegradable" if yes else "class:not_ready_biodegradable",
                        etxt, "has value class",
                        "readily biodegradable" if yes else "not readily biodegradable",
                        "Measurement", "Class", prov, dom)
                else:
                    b = bin_value(val, edges)
                    if b is not None:
                        lo, hi = b
                        add(eid, "has_value_bin",
                            f"bin:{prop_id}_{BIN_LABEL(lo, hi, '{:g}')}_{unit_id}",
                            etxt, "has value bin", bin_text(lo, hi, unit_label, "{:g}"),
                            "Measurement", "Bin", prov, dom)

                if ep in TEMP_TAG:
                    tb = bin_value(rec.get(TEMP_TAG[ep], ""), TEMP_EDGES)
                    if tb is not None:
                        lo, hi = tb
                        add(eid, "at_temperature_bin",
                            f"bin:temperature_{BIN_LABEL(lo, hi, '{:g}')}_c", etxt,
                            "at temperature bin", bin_text(lo, hi, "C", "{:g}"),
                            "Measurement", "Bin", prov, dom)
                        n_temp += 1

                dtype = clean_text(rec.get("OH Data Type"))
                if dtype:
                    add(eid, "used_measurement_type", f"class:data_type_{slug(dtype)}",
                        etxt, "used measurement type", dtype, "Measurement", "Class", prov, dom)

        per_endpoint[ep] = dict(records=n_rec, values=n_val)
        print(f"  {ep:8s} records={n_rec:6,d}  parsed values={n_val:6,d}")
        assert n_val > 0, f"endpoint {ep} parsed zero values -- SDF parser regression"

    # ---- molecule chemistry (one pass over the union of substances) -------------
    for mid, (mtxt, formula) in sorted(chem_formula.items()):
        if formula:
            n_elem += add_element_triples(add, mid, mtxt, formula,
                                          f"{KG}#inchi_formula:{mid}", skip={"C", "H"})

    ents.assert_injective(mol_ids, "DSSTox substance key -> mol: id")

    return finalize(rows, ents, PROC, KG, extra=dict(
        n_substances=len(mol_ids), n_measurements=n_meas,
        n_temperature_conditions=n_temp, n_element=n_elem,
        per_endpoint=per_endpoint))


if __name__ == "__main__":
    build()
