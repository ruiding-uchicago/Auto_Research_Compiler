"""Phase-0 harvester — Open DAC 2023 (ODAC23) MOF / direct-air-capture KG (id="odac23").

WHY odac23 AND NOT odac25 (this was the assignment; read this first)
--------------------------------------------------------------------
The task asked for **ODAC25**.  ODAC25 is *not harvestable under the harvest conventions
section 6*, which forbids "registration-walled bulk".  Verified 2026-07-18:

    $ curl -s https://huggingface.co/api/datasets/facebook/ODAC25
    {"error":"Invalid username or password."}

and the HuggingFace landing page states the repo is gated — "You need to agree to
share your contact information to access this model", requiring legal name, date
of birth and organization.  The same 401 comes back for every repo-name variant
(`datasets/facebook/ODAC25`, `datasets/fairchem/ODAC25`, `datasets/facebook/OpenDAC25`);
only the *model checkpoints* repo (`models/facebook/ODAC25`) is publicly listable,
and it holds no data.  The ODAC25 *licence* is CC-BY-4.0, but the access path is
contact-walled, so it fails the redistribution-path test rather than the licence
test.

ODAC23 — the direct predecessor, same group, same PBE+D3/VASP level of theory,
same MOF-DAC science — is served unauthenticated from dl.fbaipublicfiles.com and
IS harvestable.  It is delivered here under its own honest id, `odac23`.
Difference in scope to state plainly: ODAC23 covers **CO2 and H2O only**;
the N2 and O2 adsorbates promised by ODAC25 are NOT in this KG.

Source
------
  docs  : https://github.com/facebookresearch/fairchem/blob/main/docs/dac/datasets/odac23.md
  paper : Sriram, Choi, Yu, Brabson, Das, Ulissi, Uyttendaele, Medford, Sholl,
          "The Open DAC 2023 Dataset and Challenges for Sorbent Discovery in
          Direct Air Capture", arXiv:2311.00341 (2023)

LICENSE (read, not assumed) — the dataset doc states verbatim:
    "The OpenDAC 2023 (ODAC23) dataset is licensed under a Creative Commons
     Attribution 4.0 License."  (https://creativecommons.org/licenses/by/4.0/legalcode)
=> CC-BY-4.0.

Raw files (exact download command)
----------------------------------
    curl -sL -o data/raw/odac23/odac23_is2r.tar.gz \
      https://dl.fbaipublicfiles.com/dac/datasets/odac23_is2r.tar.gz
    tar -xzf data/raw/odac23/odac23_is2r.tar.gz -C data/raw/odac23/x

*** TRAJECTORY LAYER (harvest conventions section 5) ***
ODAC23 ships S2EF (~1M frames from every relaxation trajectory, a 172 GB
tarball) and IS2RE (relaxed end points only, 809 MB).  We use the **IS2RE
layer only** and never download S2EF.  Each IS2RE record already carries
`y_relaxed`, the *referenced* adsorption energy of the relaxed structure, so no
frame ever reaches the KG.  Splits used: `train` + `val` (166,222 labelled
records).  The five `*_no_targets` test splits carry no energies and are dropped.

*** SECOND COLLAPSE: configurations, not just frames ***
ODAC23 places each gas molecule in MANY candidate positions inside the same
framework — a mean of ~5.4 configurations per (MOF variant, gas loading), each
its own relaxation.  Emitting one triple per configuration would be the same
fabricated-redundancy failure at one level up.  We therefore aggregate to the
**minimum (most stable) y_relaxed per (MOF variant, gas loading)**, which is the
physically meaningful adsorption energy — the global-minimum binding
configuration, exactly the quantity AdsorbML-style workflows report.  The number
of configurations that were searched is kept as an explicit
`sampled_n_configurations` edge rather than being thrown away, because it is a
genuine confidence signal about that minimum.
166,222 records -> ~30k measurement nodes.

Schema (measurement events ARE reified, harvest conventions section 4: adsorption energy
depends on the gas mixture and on co-adsorbed water, so those conditions hang off
a `meas:` node instead of being baked into relation ids)

  samp:odac23_<variant> -is_variant_of->            mat:<refcode>      Sample -> Material
  samp:odac23_<variant> -has_open_metal_site->      class:...          Sample -> Class
  samp:odac23_<variant> -has_defect_status->        class:...          Sample -> Class
  samp:odac23_<variant> -has_adsorption_measurement-> meas:...         Sample -> Measurement
  meas:...              -adsorbs_gas->              mol:co2 | mol:h2o  Measurement -> Molecule
  meas:...              -has_gas_loading->          class:loading_...  Measurement -> Class
  meas:...              -has_adsorption_energy->    bin:...            Measurement -> Bin
  meas:...              -sampled_n_configurations-> class:...          Measurement -> Class
  mat:<refcode>         -contains_element->         elem:<sym>         Material -> Element
  mol:co2 | mol:h2o     -contains_element->         elem:<sym>         Molecule -> Element

LINEAGE / CROSS-KG JOIN (measured, not assumed — see the report)
`mat:<refcode>` is the six-character CSD refcode that leads each ODAC23 system
name (`AVIPAX_0.04_0_w_CO2_2H2O_1` -> `AVIPAX`).  ODAC23's frameworks are drawn
from CoRE MOF, so this is the natural join key to our existing `core_mof`,
`qmof` and `mofkg` KGs.  The harvest asserts nothing about that overlap — the
actual measured intersection is reported separately, because "derived from the
same upstream database" is NOT the same claim as "the entity ids intersect".

Framework elements come from the relaxed structure's own `atomic_numbers`,
restricted to framework atoms (`tags != 2`; tag 2 marks adsorbate atoms), so the
CO2/H2O atoms are not miscounted as part of the MOF.

Binning — PHYSICAL edges, not quantiles
---------------------------------------
Because we take the MINIMUM over configurations, the value is an optimal binding
energy, and direct-air-capture practice has real thresholds for it.  Edges (eV):

    <= -1.0    strong chemisorption   (amine-like, regeneration-limited)
  -1.0..-0.6   moderate chemisorption
  -0.6..-0.4   strong physisorption   (the DAC sweet spot)
  -0.4..-0.2   weak physisorption
  -0.2.. 0.0   very weak binding
     >  0.0    unbound / repulsive

This is the one place in this batch where physical edges beat quantiles, and it
is deliberate: quintiles of ODAC23's own distribution would put three of five
cut points inside the -0.9..-0.26 eV physisorption band and tell a DAC reader
nothing.

provenance / year / doi
-----------------------
provenance = "odac23#<variant>|<gas>", plus the winning sid.  doi is the arXiv
DOI 10.48550/arXiv.2311.00341 (a genuinely registered DOI, not invented).
No per-system year, so `year` is omitted.

Run:
    python -m data_pipeline.harvest_odac23
"""
from __future__ import annotations

import glob
import os
import pickle
import re
import subprocess
import tarfile

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed")
RAW = os.path.join(DATA_ROOT, "raw")

_KG = "odac23"
_RAW_DIR = os.path.join(RAW, _KG)
_TAR = os.path.join(_RAW_DIR, "odac23_is2r.tar.gz")
_EXTRACT = os.path.join(_RAW_DIR, "x")
_IS2R = os.path.join(_EXTRACT, "is2r")
_OUT_DIR = os.path.join(PROC, _KG)

_URL = "https://dl.fbaipublicfiles.com/dac/datasets/odac23_is2r.tar.gz"
DOI = "10.48550/arXiv.2311.00341"
SPLITS = ("train", "val")            # the *_no_targets splits carry no energies

COLUMNS = ["head_id", "relation_id", "tail_id",
           "head_text", "relation_text", "tail_text",
           "head_type", "tail_type", "source_domain", "provenance", "doi"]

# Z -> symbol, enough for every element ODAC23 frameworks use
_Z2SYM = {
    1: "H", 3: "Li", 4: "Be", 5: "B", 6: "C", 7: "N", 8: "O", 9: "F", 11: "Na",
    12: "Mg", 13: "Al", 14: "Si", 15: "P", 16: "S", 17: "Cl", 19: "K", 20: "Ca",
    21: "Sc", 22: "Ti", 23: "V", 24: "Cr", 25: "Mn", 26: "Fe", 27: "Co", 28: "Ni",
    29: "Cu", 30: "Zn", 31: "Ga", 32: "Ge", 33: "As", 34: "Se", 35: "Br", 37: "Rb",
    38: "Sr", 39: "Y", 40: "Zr", 41: "Nb", 42: "Mo", 43: "Tc", 44: "Ru", 45: "Rh",
    46: "Pd", 47: "Ag", 48: "Cd", 49: "In", 50: "Sn", 51: "Sb", 52: "Te", 53: "I",
    55: "Cs", 56: "Ba", 57: "La", 58: "Ce", 59: "Pr", 60: "Nd", 62: "Sm", 63: "Eu",
    64: "Gd", 65: "Tb", 66: "Dy", 67: "Ho", 68: "Er", 69: "Tm", 70: "Yb", 71: "Lu",
    72: "Hf", 73: "Ta", 74: "W", 75: "Re", 76: "Os", 77: "Ir", 78: "Pt", 79: "Au",
    80: "Hg", 81: "Tl", 82: "Pb", 83: "Bi", 88: "Ra", 89: "Ac", 90: "Th",
    91: "Pa", 92: "U", 93: "Np", 94: "Pu",
}

# physical adsorption-energy edges (eV), see module docstring
_ADS_EDGES = [-np.inf, -1.0, -0.6, -0.4, -0.2, 0.0, np.inf]
_ADS_LABEL = [
    ("adsorption_energy_below_neg1_0_ev", "strong chemisorption (below -1.0 eV)"),
    ("adsorption_energy_neg1_0_to_neg0_6_ev", "moderate chemisorption (-1.0 to -0.6 eV)"),
    ("adsorption_energy_neg0_6_to_neg0_4_ev", "strong physisorption (-0.6 to -0.4 eV)"),
    ("adsorption_energy_neg0_4_to_neg0_2_ev", "weak physisorption (-0.4 to -0.2 eV)"),
    ("adsorption_energy_neg0_2_to_0_ev", "very weak binding (-0.2 to 0.0 eV)"),
    ("adsorption_energy_above_0_ev", "unbound or repulsive (above 0.0 eV)"),
]


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------

def download() -> None:
    if os.path.isdir(_IS2R):
        return
    os.makedirs(_RAW_DIR, exist_ok=True)
    if not os.path.exists(_TAR):
        subprocess.run(["curl", "-sL", "-C", "-", "-o", _TAR, _URL], check=True)
    os.makedirs(_EXTRACT, exist_ok=True)
    with tarfile.open(_TAR) as tf:
        tf.extractall(_EXTRACT)


# ---------------------------------------------------------------------------
# IS2RE records  (relaxed end points only)
# ---------------------------------------------------------------------------

def read_is2re() -> list[dict]:
    import lmdb

    recs: list[dict] = []
    for split in SPLITS:
        d = os.path.join(_IS2R, split)
        if not os.path.isdir(d):
            raise FileNotFoundError(d)
        for f in sorted(glob.glob(os.path.join(d, "*.lmdb"))):
            env = lmdb.open(f, subdir=False, readonly=True, lock=False, readahead=False)
            with env.begin() as txn:
                for _key, val in txn.cursor():
                    obj = pickle.loads(val)
                    # PyG Data pickles keep their payload in a GlobalStorage
                    # mapping (NOT a plain dict); the per-file b'length'
                    # bookkeeping key is a bare int with neither.
                    store = obj.__dict__.get("_store") if hasattr(obj, "__dict__") else None
                    if store is None or "y_relaxed" not in store:
                        continue
                    z = store["atomic_numbers"]
                    tags = store["tags"]
                    framework = {int(a) for a, t in zip(z.tolist(), tags.tolist()) if int(t) != 2}
                    recs.append({
                        "name": str(store["name"]),
                        "nco2": int(store["nco2"]),
                        "nh2o": int(store["nh2o"]),
                        "oms": bool(store["oms"]),
                        "defective": bool(store["defective"]),
                        "y": float(store["y_relaxed"]),
                        "sid": int(store["sid"]),
                        "split": split,
                        "framework_z": framework,
                    })
            env.close()
    return recs


# ---------------------------------------------------------------------------
# id helpers + injectivity guard
# ---------------------------------------------------------------------------

class IdMap:
    """Surface form -> id, ASSERTING injectivity (no silent entity merges)."""

    def __init__(self, name: str, prefix: str):
        self.name, self.prefix = name, prefix
        self._fwd: dict[str, str] = {}
        self._rev: dict[str, str] = {}

    def __call__(self, raw: str, slug: str) -> str:
        raw = str(raw)
        if raw in self._fwd:
            return self._fwd[raw]
        ident = f"{self.prefix}:{slug}"
        clash = self._rev.get(ident)
        if clash is not None:
            raise AssertionError(
                f"id collision in {self.name}: {raw!r} and {clash!r} both -> {ident!r}")
        self._fwd[raw], self._rev[ident] = ident, raw
        return ident


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s).lower()).strip("_")


def _gas_key(nco2: int, nh2o: int) -> tuple[str, str]:
    parts_id, parts_tx = [], []
    if nco2:
        parts_id.append(f"{nco2}co2")
        parts_tx.append(f"{nco2} CO2")
    if nh2o:
        parts_id.append(f"{nh2o}h2o")
        parts_tx.append(f"{nh2o} H2O")
    return "_".join(parts_id), " + ".join(parts_tx)


def _nconf_class(n: int) -> tuple[str, str]:
    if n <= 2:
        return "configurations_1_2", "1-2 configurations searched"
    if n <= 5:
        return "configurations_3_5", "3-5 configurations searched"
    if n <= 10:
        return "configurations_6_10", "6-10 configurations searched"
    return "configurations_11_plus", "11 or more configurations searched"


def _ads_bin(y: float) -> tuple[str, str]:
    i = int(np.digitize([y], _ADS_EDGES[1:-1], right=True)[0])
    slug, text = _ADS_LABEL[i]
    return f"bin:{slug}", text


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def parse() -> pd.DataFrame:
    recs = read_is2re()
    print(f"  [odac23] IS2RE labelled records (train+val) = {len(recs):,}")

    # --- collapse configurations -> one most-stable value per (variant, gas) --
    agg: dict[tuple[str, int, int], dict] = {}
    variant_meta: dict[str, dict] = {}
    for r in recs:
        variant = r["name"].split("_w_")[0]
        key = (variant, r["nco2"], r["nh2o"])
        a = agg.get(key)
        if a is None:
            agg[key] = {"y": r["y"], "sid": r["sid"], "n": 1}
        else:
            a["n"] += 1
            if r["y"] < a["y"]:
                a["y"], a["sid"] = r["y"], r["sid"]
        vm = variant_meta.setdefault(
            variant, {"oms": r["oms"], "defective": r["defective"], "z": set()})
        vm["z"] |= r["framework_z"]

    nconf = np.array([a["n"] for a in agg.values()])
    print(f"  [odac23] {len(recs):,} configurations -> {len(agg):,} (variant, gas) "
          f"measurements; mean {nconf.mean():.1f} configs each, max {nconf.max()}")
    print(f"  [odac23] {len(variant_meta):,} MOF variants over "
          f"{len({v.split('_')[0] for v in variant_meta}):,} CSD refcodes")

    id_mof = IdMap("MOF refcode", "mat")
    id_var = IdMap("MOF variant", "samp")
    id_meas = IdMap("adsorption measurement", "meas")
    id_gas = IdMap("gas loading", "class")
    id_elem = IdMap("element", "elem")

    rows: list[tuple] = []

    def emit(hid, htext, htype, rid, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rid, tid, htext, rtext, ttext, htype, ttype, _KG, prov, DOI))

    # --- framework-level triples ------------------------------------------
    refcode_z: dict[str, set[int]] = {}
    for variant, vm in variant_meta.items():
        refcode_z.setdefault(variant.split("_")[0], set()).update(vm["z"])

    unknown_z: set[int] = set()
    for refcode in sorted(refcode_z):
        m_id = id_mof(refcode, _slug(refcode))
        prov = f"odac23#{refcode}"
        for z in sorted(refcode_z[refcode]):
            sym = _Z2SYM.get(z)
            if sym is None:
                unknown_z.add(z)
                continue
            emit(m_id, refcode, "Material", "contains_element", "contains element",
                 id_elem(sym, sym.lower()), sym, "Element", prov)
    if unknown_z:
        print(f"  [odac23] WARNING unmapped atomic numbers skipped: {sorted(unknown_z)}")

    # --- adsorbate molecules ----------------------------------------------
    for formula, sym_list in (("CO2", ["C", "O"]), ("H2O", ["H", "O"])):
        g_id = f"mol:{formula.lower()}"
        for sym in sym_list:
            emit(g_id, formula, "Molecule", "contains_element", "contains element",
                 id_elem(sym, sym.lower()), sym, "Element", "odac23#adsorbates")

    # --- variant-level triples --------------------------------------------
    for variant in sorted(variant_meta):
        vm = variant_meta[variant]
        v_id = id_var(variant, "odac23_" + _slug(variant))
        prov = f"odac23#{variant}"
        emit(v_id, variant, "Sample", "is_variant_of", "is variant of",
             id_mof(variant.split("_")[0], _slug(variant.split("_")[0])),
             variant.split("_")[0], "Material", prov)
        emit(v_id, variant, "Sample", "has_open_metal_site", "has open metal site",
             "class:open_metal_site_present" if vm["oms"] else "class:open_metal_site_absent",
             "open metal site present" if vm["oms"] else "open metal site absent",
             "Class", prov)
        emit(v_id, variant, "Sample", "has_defect_status", "has defect status",
             "class:defective_framework" if vm["defective"] else "class:pristine_framework",
             "defective framework" if vm["defective"] else "pristine framework",
             "Class", prov)

    # --- measurement-level triples ----------------------------------------
    for (variant, nco2, nh2o) in sorted(agg):
        a = agg[(variant, nco2, nh2o)]
        gkey, gtx = _gas_key(nco2, nh2o)
        v_id = id_var(variant, "odac23_" + _slug(variant))
        m_id = id_meas(f"{variant}|{gkey}", f"odac23_{_slug(variant)}_{gkey}")
        m_tx = f"{variant} with {gtx}"
        prov = f"odac23#{variant}|{gkey}|sid:{a['sid']}"

        emit(v_id, variant, "Sample", "has_adsorption_measurement",
             "has adsorption measurement", m_id, m_tx, "Measurement", prov)
        for formula, n in (("CO2", nco2), ("H2O", nh2o)):
            if n:
                emit(m_id, m_tx, "Measurement", "adsorbs_gas", "adsorbs gas",
                     f"mol:{formula.lower()}", formula, "Molecule", prov)
        emit(m_id, m_tx, "Measurement", "has_gas_loading", "has gas loading",
             id_gas(gkey, "loading_" + gkey), f"loading of {gtx}", "Class", prov)
        b_id, b_tx = _ads_bin(a["y"])
        emit(m_id, m_tx, "Measurement", "has_adsorption_energy", "has adsorption energy",
             b_id, b_tx, "Bin", prov)
        c_slug, c_tx = _nconf_class(a["n"])
        emit(m_id, m_tx, "Measurement", "sampled_n_configurations",
             "sampled n configurations", f"class:{c_slug}", c_tx, "Class", prov)

    out = pd.DataFrame(rows, columns=COLUMNS)
    out = out.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    out = out[out.head_id != out.tail_id].reset_index(drop=True)
    for side in ("head", "tail"):
        g = out.groupby(f"{side}_id")[f"{side}_text"].nunique()
        assert (g <= 1).all(), f"{side}_id with >1 text: {g[g > 1].index[:3].tolist()}"
    return out


def _write(df: pd.DataFrame):
    os.makedirs(_OUT_DIR, exist_ok=True)
    df.to_parquet(os.path.join(_OUT_DIR, "triples.parquet"), index=False)
    ent = pd.concat([
        df[["head_id", "head_text", "head_type"]].rename(
            columns={"head_id": "id", "head_text": "text", "head_type": "type"}),
        df[["tail_id", "tail_text", "tail_type"]].rename(
            columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}),
    ], ignore_index=True).drop_duplicates(subset="id").sort_values("id")
    ent.to_csv(os.path.join(_OUT_DIR, "entities.tsv"), sep="\t", index=False)
    rel = (df[["relation_id", "relation_text"]].drop_duplicates(subset="relation_id")
           .sort_values("relation_id"))
    rel.to_csv(os.path.join(_OUT_DIR, "relations.tsv"), sep="\t", index=False)
    return ent, rel


def harvest_odac23() -> None:
    download()
    df = parse()
    assert len(df) > 0
    ent, rel = _write(df)
    print(f"[odac23] triples={len(df):,}  entities={len(ent):,}  relations={len(rel)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_odac23()
