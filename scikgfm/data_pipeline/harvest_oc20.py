"""Phase-0 harvester — Open Catalyst 2020 (OC20) adsorption KG (id="oc20").

Source
------
OC20, FAIR Chemistry / Open Catalyst Project.
  docs  : https://github.com/facebookresearch/fairchem/blob/main/docs/catalysts/datasets/oc20.md
  paper : Chanussot, Das, Goyal, Lavril, Shuaibi, Riviere, Tran, Heras-Domingo,
          Ho, Hu, Palizhati, Sriram, Wood, Yoon, Parikh, Zitnick, Ulissi,
          "Open Catalyst 2020 (OC20) Dataset and Community Challenges",
          ACS Catalysis 2021, doi:10.1021/acscatal.0c04525

LICENSE (read, not assumed) — the dataset doc's overview card states:
    "License | CC-BY-4.0"   (https://creativecommons.org/licenses/by/4.0/legalcode)
=> CC-BY-4.0.

*** TRAJECTORY LAYER (harvest conventions section 5) ***
OC20's headline number, "133M DFT calculations", is 133,934,018 *relaxation
frames* (the S2EF task, a 225 GB tarball).  Those frames are ~460k relaxations
sampled every few steps; one triple per frame would manufacture ~290 near-
duplicate rows per real system.  We use the **IS2RE layer only** — one relaxed
adsorption energy per (bulk, facet, adsorbate, site) system — and never download
S2EF at all.  `y_relaxed` in the IS2RE lmdbs is already the *referenced*
adsorption energy (bare slab + gas references subtracted), so it is directly
comparable across systems and needs no further arithmetic.

Which IS2RE systems (and the bias measurement that justified it)
----------------------------------------------------------------
The IS2RE tarball is 8.1 GB compressed / 97 GB extracted, dominated by
`all/train` (460,328 systems).  The per-KG cap is ~2M triples and this schema
emits ~7 triples/system, so ~200k systems is already the most we can carry.  We
therefore extract five members and delete the rest:

    data/is2re/100k/train      100,000 systems
    data/is2re/all/val_id       24,943
    data/is2re/all/val_ood_ads  24,961
    data/is2re/all/val_ood_cat  24,963
    data/is2re/all/val_ood_both 24,987
                        total  199,854 systems, all with y_relaxed

`100k/train` is OC20's own nested random subset of the train split, NOT a head
slice.  Verified against the full 640,081-system train population in
`oc20_data_mapping.pkl`:

    catalyst class   sample {0:48.2, 2:26.8, 1:23.2, 3:1.8}
                     pop    {0:46.2, 2:27.8, 1:23.1, 3:2.9}
    anomaly flag     sample {0:74.8, 1:17.3, 2:3.8, 3:3.3, 4:0.8}
                     pop    {0:72.3, 1:17.7, 2:5.1, 3:3.9, 4:1.0}
    adsorbate mix    relative proportions match within ~1.35x uniformly

i.e. no meaningful skew.  The four val splits ARE skewed by construction — they
hold out specific adsorbates (`ood_ads`) and catalyst compositions (`ood_cat`) —
and including them enriches those adsorbates: `*CH` goes from 2.0% of train to
5.6% of the harvested set.  That is stated rather than hidden; it is accepted
deliberately because OOD catalysts/adsorbates add real chemical coverage a KG
wants, and no downstream claim here depends on matching OC20's train marginal.

Raw files (exact download commands)
-----------------------------------
    curl -sL -o data/raw/oc20/oc20_data_mapping.pkl \
      https://dl.fbaipublicfiles.com/opencatalystproject/data/oc20_data_mapping.pkl
    curl -sL -o /tmp/is2res.tar.gz \
      https://dl.fbaipublicfiles.com/opencatalystproject/data/is2res_train_val_test_lmdbs.tar.gz
    tar -xzf /tmp/is2res.tar.gz -C data/raw/oc20/x \
      is2res_train_val_test_lmdbs/data/is2re/100k/train/data.lmdb \
      is2res_train_val_test_lmdbs/data/is2re/all/val_id/data.lmdb \
      is2res_train_val_test_lmdbs/data/is2re/all/val_ood_ads/data.lmdb \
      is2res_train_val_test_lmdbs/data/is2re/all/val_ood_cat/data.lmdb \
      is2res_train_val_test_lmdbs/data/is2re/all/val_ood_both/data.lmdb

The extracted lmdbs are 25 GB.  `extract_energies()` distils them to
data/raw/oc20/is2re_relaxed.json (10 MB: sid -> [y_relaxed, natoms, split]),
after which both the tarball and the lmdbs are deleted.  Only the 10 MB JSON and
the 208 MB mapping pickle are kept.

Schema (the `samp:` node reifies the DFT calculation — every conditioning fact,
facet / adsorbate / termination / anomaly, hangs off it, so nothing is baked into
a relation id per harvest conventions section 4)

  samp:oc20_<sid> -derived_from_bulk->        mat:<mp-id>        Sample   -> Material
  samp:oc20_<sid> -has_miller_index->         class:miller_...   Sample   -> Class
  samp:oc20_<sid> -has_adsorbate->            mol:<formula>      Sample   -> Molecule
  samp:oc20_<sid> -has_surface_termination->  class:top|bottom   Sample   -> Class
  samp:oc20_<sid> -has_relaxation_anomaly->   class:...          Sample   -> Class
  samp:oc20_<sid> -has_adsorption_energy->    bin:...            Sample   -> Bin
  mat:<mp-id>     -has_catalyst_class->       class:...          Material -> Class
  mat:<mp-id>     -contains_element->         elem:<sym>         Material -> Element
  mat:<mp-id>     -in_chemical_system->       class:chemsys_...  Material -> Class
  mol:<formula>   -contains_element->         elem:<sym>         Molecule -> Element

`mat:mp-*` is the Materials Project id, the SAME namespace oc22 / jarvis_dft /
oqmd / qmof use, and `elem:*` is the shared periodic table — so OC20 surfaces
reach bulk-materials KGs by two independent routes.

Adsorbate identity (a deliberate safety check)
----------------------------------------------
The mapping carries both `ads_id` (OC20's internal 0-81 index) and `ads_symbols`
(e.g. `*CH2*CH2`).  We key the `mol:` node on the FORMULA so it shares a
namespace with oc22 / odac23, but we first assert `ads_id <-> ads_symbols` is a
bijection (measured: 82 <-> 82, zero many-to-one either way) and then assert the
slug map is injective.  Formula slugs are the exact place a previous harvest
merged distinct species, so `*CH2*CH2` -> `ch2_ch2` vs `*CH2CH2` -> `ch2ch2` is
kept separable rather than squashed.

Binning
-------
Adsorption energy is binned by **quintiles of this KG's own distribution**
(edges printed by the script).  Quantiles rather than the physical
chemisorption/physisorption thresholds used for odac23: OC20 pools 82 chemically
very different adsorbates on one energy axis, so a single set of physical cut
points would be meaningless across the pool.

Not harvested from the mapping, and why
---------------------------------------
`shift` (c-direction surface-cut offset) and `adsorption_site` (Cartesian
coordinates of binding atoms) are continuous *geometric construction
parameters*, not properties; binning them would produce arbitrary tails with no
scientific reading.  `bulk_id` is redundant with `bulk_mpid`.

provenance / year / doi
-----------------------
provenance = "oc20#sid:<sid>".  doi = the OC20 dataset paper (true of every row).
No per-system year, so `year` is omitted.

Run:
    python -m data_pipeline.harvest_oc20
"""
from __future__ import annotations

import glob
import json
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

_KG = "oc20"
_RAW_DIR = os.path.join(RAW, _KG)
_MAP_PKL = os.path.join(_RAW_DIR, "oc20_data_mapping.pkl")
_ENERGY_JSON = os.path.join(_RAW_DIR, "is2re_relaxed.json")
_EXTRACT = os.path.join(_RAW_DIR, "x")
_OUT_DIR = os.path.join(PROC, _KG)

_MAP_URL = "https://dl.fbaipublicfiles.com/opencatalystproject/data/oc20_data_mapping.pkl"
_TAR_URL = ("https://dl.fbaipublicfiles.com/opencatalystproject/data/"
            "is2res_train_val_test_lmdbs.tar.gz")
_TAR = os.path.join(_RAW_DIR, "is2res_train_val_test_lmdbs.tar.gz")

_ROOT = "is2res_train_val_test_lmdbs/data/is2re"
_MEMBERS = [
    ("100k_train", f"{_ROOT}/100k/train/data.lmdb"),
    ("val_id", f"{_ROOT}/all/val_id/data.lmdb"),
    ("val_ood_ads", f"{_ROOT}/all/val_ood_ads/data.lmdb"),
    ("val_ood_cat", f"{_ROOT}/all/val_ood_cat/data.lmdb"),
    ("val_ood_both", f"{_ROOT}/all/val_ood_both/data.lmdb"),
]

DOI = "10.1021/acscatal.0c04525"

COLUMNS = ["head_id", "relation_id", "tail_id",
           "head_text", "relation_text", "tail_text",
           "head_type", "tail_type", "source_domain", "provenance", "doi"]

_FORMULA_RE = re.compile(r"([A-Z][a-z]?)(\d*)")

CATALYST_CLASS = {
    0: ("intermetallic_catalyst", "intermetallic"),
    1: ("metalloid_catalyst", "metalloid"),
    2: ("non_metal_catalyst", "non-metal"),
    3: ("halide_catalyst", "halide"),
}
ANOMALY = {
    0: ("no_relaxation_anomaly", "no anomaly"),
    1: ("adsorbate_dissociation", "adsorbate dissociation"),
    2: ("adsorbate_desorption", "adsorbate desorption"),
    3: ("surface_reconstruction", "surface reconstruction"),
    4: ("incorrect_chcoh_placement", "incorrect CHCOH placement"),
}


# ---------------------------------------------------------------------------
# Download / distil
# ---------------------------------------------------------------------------

def download() -> None:
    os.makedirs(_RAW_DIR, exist_ok=True)
    if not (os.path.exists(_MAP_PKL) and os.path.getsize(_MAP_PKL) > 100_000_000):
        subprocess.run(["curl", "-sL", "-C", "-", "-o", _MAP_PKL, _MAP_URL], check=True)
    if os.path.exists(_ENERGY_JSON):
        return
    if not os.path.isdir(_EXTRACT):
        if not os.path.exists(_TAR):
            subprocess.run(["curl", "-sL", "-C", "-", "-o", _TAR, _TAR_URL], check=True)
        os.makedirs(_EXTRACT, exist_ok=True)
        with tarfile.open(_TAR) as tf:
            for _name, member in _MEMBERS:
                tf.extract(member, _EXTRACT)
    extract_energies()


def extract_energies() -> None:
    """25 GB of IS2RE lmdbs -> a 10 MB sid -> [y_relaxed, natoms, split] JSON."""
    import lmdb

    out: dict[int, list] = {}
    for name, member in _MEMBERS:
        path = os.path.join(_EXTRACT, member)
        for f in sorted(glob.glob(path)):
            env = lmdb.open(f, subdir=False, readonly=True, lock=False, readahead=False)
            with env.begin() as txn:
                for _k, v in txn.cursor():
                    obj = pickle.loads(v)
                    if not hasattr(obj, "__dict__"):
                        continue                       # b'length' bookkeeping key
                    d = obj.__dict__
                    y = d.get("y_relaxed")
                    if y is None:
                        continue
                    out[int(d["sid"])] = [float(y), int(d["natoms"]), name]
            env.close()
        print(f"  [oc20] read {name}")
    with open(_ENERGY_JSON, "w") as fh:
        json.dump(out, fh)
    print(f"  [oc20] distilled {len(out):,} relaxed energies -> {_ENERGY_JSON}")


# ---------------------------------------------------------------------------
# Binning — quintiles of this KG's own distribution
# ---------------------------------------------------------------------------

def _sig(x: float) -> str:
    if x == 0:
        return "0"
    a = abs(x)
    d = 2 if a >= 10 else (3 if a >= 1 else 4)
    return f"{x:.{d}g}".replace("+", "").replace("e0", "e")


def quantile_bins(values, prop: str, unit: str, n: int = 5):
    v = np.asarray(values, dtype=float)
    finite = v[np.isfinite(v)]
    qs = np.quantile(finite, np.linspace(0, 1, n + 1))
    edges = np.unique(qs)
    lo_lab = [_sig(e) for e in edges[:-1]]
    hi_lab = [_sig(e) for e in edges[1:]]
    edges[0], edges[-1] = -np.inf, np.inf
    lo_lab[0], hi_lab[-1] = "min", "max"
    idx = np.digitize(v, edges[1:-1], right=False)

    uslug = re.sub(r"[^a-z0-9]+", "_", unit.lower()).strip("_")
    pretty = prop.replace("_", " ")
    ids, texts = [], []
    for raw, i in zip(v, idx):
        if not np.isfinite(raw):
            ids.append(None)
            texts.append(None)
            continue
        lo, hi = lo_lab[i], hi_lab[i]
        # keep the sign; a bare [^a-z0-9] squash collides -1..-0.5 with 1..0.5
        slug = re.sub(r"[^a-z0-9]+", "_",
                      f"{lo}_{hi}".lower().replace("-", "neg")).strip("_")
        ids.append(f"bin:{prop}_{slug}_{uslug}")
        if lo == "min":
            texts.append(f"{pretty} below {hi} {unit}")
        elif hi == "max":
            texts.append(f"{pretty} above {lo} {unit}")
        else:
            texts.append(f"{pretty} {lo} to {hi} {unit}")
    print(f"  [bins] {prop} ({unit}) quintile edges: " + ", ".join(_sig(e) for e in qs))
    return ids, texts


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


def _miller_slug(mi) -> str:
    """(2, 0, -1) -> '2_0_n1'.  A [^a-z0-9] squash would drop the minus sign
    and merge (2,0,-1) with (2,0,1)."""
    return "_".join(("n" + str(-int(x))) if int(x) < 0 else str(int(x)) for x in mi)


def _ads_slug(sym: str) -> str:
    """'*CH2*CH2' -> 'ch2_ch2' (kept distinct from '*CH2CH2' -> 'ch2ch2')."""
    return re.sub(r"[^a-z0-9]+", "_", str(sym).lower()).strip("_")


def _elements(formula: str) -> list[str]:
    out: list[str] = []
    for sym, _ in _FORMULA_RE.findall(str(formula).replace("*", "")):
        if sym and sym not in out:
            out.append(sym)
    return out


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def parse() -> pd.DataFrame:
    mapping = pickle.load(open(_MAP_PKL, "rb"))
    energy = {int(k): v for k, v in json.load(open(_ENERGY_JSON)).items()}
    print(f"  [oc20] mapping systems={len(mapping):,}  harvested systems={len(energy):,}")

    # ads_id <-> ads_symbols must be a bijection before we key mol: on the formula
    by_id: dict[int, set] = {}
    for v in mapping.values():
        if v.get("ads_id") is not None:
            by_id.setdefault(int(v["ads_id"]), set()).add(v.get("ads_symbols"))
    assert all(len(s) == 1 for s in by_id.values()), "ads_id -> multiple ads_symbols"
    by_sym: dict[str, set] = {}
    for i, s in by_id.items():
        by_sym.setdefault(next(iter(s)), set()).add(i)
    assert all(len(s) == 1 for s in by_sym.values()), "ads_symbols -> multiple ads_id"
    print(f"  [oc20] adsorbate identity checked: {len(by_id)} ads_id <-> {len(by_sym)} formulas")

    sids = sorted(energy)
    y = np.array([energy[s][0] for s in sids], dtype=float)
    e_id, e_tx = quantile_bins(y, "adsorption_energy", "eV")

    id_mat = IdMap("bulk material", "mat")
    id_mol = IdMap("adsorbate", "mol")
    id_elem = IdMap("element", "elem")
    id_facet = IdMap("miller index", "class")
    id_chem = IdMap("chemical system", "class")
    id_samp = IdMap("system", "samp")

    rows: list[tuple] = []

    def emit(hid, htext, htype, rid, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rid, tid, htext, rtext, ttext, htype, ttype, _KG, prov, DOI))

    seen_mat: set[str] = set()
    seen_mol: set[str] = set()
    missing = 0

    for i, sid in enumerate(sids):
        m = mapping.get(f"random{sid}")
        if m is None:
            missing += 1
            continue
        prov = f"oc20#sid:{sid}"
        s_id = id_samp(sid, f"oc20_{sid}")
        s_tx = f"OC20 system random{sid}"

        # --- bulk material -------------------------------------------------
        mpid = m.get("bulk_mpid")
        if mpid:
            b_tx = str(m.get("bulk_symbols") or mpid)
            b_id = id_mat(mpid, str(mpid).strip().lower())
            emit(s_id, s_tx, "Sample", "derived_from_bulk", "derived from bulk",
                 b_id, b_tx, "Material", prov)
            if b_id not in seen_mat:
                seen_mat.add(b_id)
                cls = CATALYST_CLASS.get(m.get("class"))
                if cls:
                    emit(b_id, b_tx, "Material", "has_catalyst_class", "has catalyst class",
                         f"class:{cls[0]}", cls[1], "Class", prov)
                els = _elements(m.get("bulk_symbols") or "")
                for e in els:
                    emit(b_id, b_tx, "Material", "contains_element", "contains element",
                         id_elem(e, e.lower()), e, "Element", prov)
                if els:
                    key = "-".join(sorted(els))
                    emit(b_id, b_tx, "Material", "in_chemical_system", "in chemical system",
                         id_chem(key, "chemsys_" + key.lower()),
                         f"{key} chemical system", "Class", prov)

        # --- facet + termination -------------------------------------------
        mi = m.get("miller_index")
        if mi is not None:
            emit(s_id, s_tx, "Sample", "has_miller_index", "has miller index",
                 id_facet(tuple(mi), "miller_" + _miller_slug(mi)),
                 "(" + " ".join(str(int(x)) for x in mi) + ") facet", "Class", prov)
        top = m.get("top")
        if top is not None:
            emit(s_id, s_tx, "Sample", "has_surface_termination", "has surface termination",
                 "class:top_termination" if top else "class:bottom_termination",
                 "top termination" if top else "bottom termination", "Class", prov)

        # --- adsorbate ------------------------------------------------------
        ads = m.get("ads_symbols")
        if ads:
            a_id = id_mol(ads, _ads_slug(ads))
            emit(s_id, s_tx, "Sample", "has_adsorbate", "has adsorbate",
                 a_id, str(ads), "Molecule", prov)
            if a_id not in seen_mol:
                seen_mol.add(a_id)
                for e in _elements(ads):
                    emit(a_id, str(ads), "Molecule", "contains_element", "contains element",
                         id_elem(e, e.lower()), e, "Element", prov)

        # --- relaxation anomaly flag ---------------------------------------
        an = ANOMALY.get(m.get("anomaly"))
        if an:
            emit(s_id, s_tx, "Sample", "has_relaxation_anomaly", "has relaxation anomaly",
                 f"class:{an[0]}", an[1], "Class", prov)

        # --- the one energy, from the relaxed end point --------------------
        if e_id[i] is not None:
            emit(s_id, s_tx, "Sample", "has_adsorption_energy", "has adsorption energy",
                 e_id[i], e_tx[i], "Bin", prov)

    if missing:
        print(f"  [oc20] {missing:,} sids absent from the mapping (skipped)")

    out = pd.DataFrame(rows, columns=COLUMNS)
    out = out.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    out = out[out.head_id != out.tail_id].reset_index(drop=True)
    for side in ("head", "tail"):
        g = out.groupby(f"{side}_id")[f"{side}_text"].nunique()
        assert (g <= 1).all(), f"{side}_id with >1 text: {g[g > 1].index[:3].tolist()}"
    assert len(out) <= 2_000_000, f"{len(out)} triples exceeds the 2M cap"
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


def harvest_oc20() -> None:
    download()
    df = parse()
    assert len(df) > 0
    ent, rel = _write(df)
    print(f"[oc20] triples={len(df):,}  entities={len(ent):,}  relations={len(rel)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_oc20()
