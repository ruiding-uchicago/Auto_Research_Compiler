"""Phase-0 harvester — Open Catalyst 2022 (OC22) oxide-surface KG (id="oc22").

Source
------
OC22, FAIR Chemistry / Open Catalyst Project.
  docs   : https://github.com/facebookresearch/fairchem/blob/main/docs/catalysts/datasets/oc22.md
  paper  : Tran, Lan, Shuaibi et al., "The Open Catalyst 2022 (OC22) dataset and
           challenges for oxide electrocatalysts", ACS Catalysis 2023,
           doi:10.1021/acscatal.2c05426

LICENSE (read, not assumed) — the dataset doc states verbatim:
    "The Open Catalyst 2022 (OC22) dataset is licensed under a Creative Commons
     Attribution 4.0 License."
    (https://creativecommons.org/licenses/by/4.0/legalcode)
=> CC-BY-4.0, redistribution of derived data permitted with attribution.

Raw files (exact download commands)
-----------------------------------
    curl -sL -o data/raw/oc22/oc22_metadata.pkl \
      https://dl.fbaipublicfiles.com/opencatalystproject/data/oc22/oc22_metadata.pkl
    curl -sL -o data/raw/oc22/is2res_total.tar.gz \
      https://dl.fbaipublicfiles.com/opencatalystproject/data/oc22/is2res_total_train_val_test_lmdbs.tar.gz
    tar -xzf data/raw/oc22/is2res_total.tar.gz -C data/raw/oc22/x

`oc22_metadata.pkl` (9.8 MB) keys every one of the 62,331 OC22 systems by integer
`sid` and carries bulk_id (a Materials Project id), bulk_symbols, miller_index,
nads, ads_symbols and slab_sid (the matching CLEAN slab).
The IS2RE-Total lmdbs (109 MB compressed / 424 MB extracted) carry `y_relaxed`,
the DFT total energy of the RELAXED structure.

*** TRAJECTORY LAYER (harvest conventions section 5) ***
OC22 ships S2EF-Total (every frame of every relaxation, ~9.8M frames, 20 GB of
lmdb) and IS2RE-Total (ONE relaxed end point per system).  We use **IS2RE-Total
only** — exactly one energy per (bulk, facet, adsorbate, coverage) system.  No
intermediate relaxation frame is ever emitted.  Concretely we read 56,568 IS2RE
records and never open the 9.8M-frame S2EF tarball at all.

Adsorption energy (what the number actually is)
-----------------------------------------------
OC22 targets are DFT **total** energies, which are extensive (they scale with
slab size) and therefore meaningless as a bin on their own.  We derive two
intensive quantities:

  has_relaxed_energy_per_atom : y_relaxed / natoms                    [eV/atom]
  has_adsorption_energy       : (y_relaxed[adslab] - y_relaxed[slab]) / nads

The second uses `slab_sid` from the metadata, i.e. the SAME clean slab the
adsorbate system was built from, so the slab contribution cancels exactly.
It is *slab-referenced*, NOT gas-phase referenced (OC22 publishes no gas-phase
reference energies), so it equals the true adsorption energy plus the energy of
the isolated adsorbate fragment.  It is a valid per-adsorbate binding descriptor
and is documented as such rather than relabelled.  31,430 of the 34,682 adsorbate
systems with a relaxed energy have a clean slab that also has one.

Schema (the `samp:` node IS the reification of the DFT calculation, harvest conventions section 4:
every energy hangs off the system node together with its facet / adsorbate /
coverage conditions, so no condition is ever baked into a relation id)

  samp:oc22_<sid> -derived_from_bulk->        mat:<mp-id>       Sample   -> Material
  samp:oc22_<sid> -has_miller_index->         class:miller_...  Sample   -> Class
  samp:oc22_<sid> -has_adsorbate->            mol:<formula>     Sample   -> Molecule
  samp:oc22_<sid> -has_adsorbate_coverage->   class:coverage_.. Sample   -> Class
  samp:oc22_<sid> -on_clean_surface->         samp:oc22_<slab>  Sample   -> Sample
  samp:oc22_<sid> -has_relaxed_energy_per_atom-> bin:...        Sample   -> Bin
  samp:oc22_<sid> -has_adsorption_energy->    bin:...           Sample   -> Bin
  mat:<mp-id>     -contains_element->         elem:<sym>        Material -> Element
  mat:<mp-id>     -in_chemical_system->       class:chemsys_..  Material -> Class
  mol:<formula>   -contains_element->         elem:<sym>        Molecule -> Element

`mat:mp-*` and `elem:*` are the SAME namespaces jarvis_dft / oqmd / qmof /
supercon use, so OC22 surfaces connect to bulk-materials KGs through the
Materials Project id and through the periodic table.

Binning
-------
Both continuous properties are binned by **quintiles of this KG's own
distribution** (5 bins each).  Quintiles rather than physical decades because a
VASP total energy per atom has no canonical breakpoints, and the slab-referenced
adsorption energy inherits the adsorbate fragment energy so textbook
weak/moderate/strong thresholds would be wrong.  Edges are printed by the script.

Negative Miller indices
-----------------------
Miller indices contain negatives, e.g. (2, 2, -1).  A naive `[^a-z0-9]->_` slug
DROPS the minus sign and silently merges (2,2,-1) with (2,2,1).  Negative
components are therefore written `n1`, and an injectivity assertion over every
entity-id map guards against this class of bug generally.

provenance / year / doi
-----------------------
provenance = "oc22#sid:<sid>".  doi = the OC22 dataset paper (true of every row,
not fabricated).  There is no per-system year, so `year` is omitted entirely.

Run:
    python -m data_pipeline.harvest_oc22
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

_KG = "oc22"
_RAW_DIR = os.path.join(RAW, _KG)
_META_PKL = os.path.join(_RAW_DIR, "oc22_metadata.pkl")
_TAR = os.path.join(_RAW_DIR, "is2res_total.tar.gz")
_EXTRACT = os.path.join(_RAW_DIR, "x")
_LMDB_DIR = os.path.join(
    _EXTRACT, "is2res_total_train_val_test_lmdbs", "data", "oc22", "is2re-total")
_OUT_DIR = os.path.join(PROC, _KG)

_META_URL = "https://dl.fbaipublicfiles.com/opencatalystproject/data/oc22/oc22_metadata.pkl"
_TAR_URL = ("https://dl.fbaipublicfiles.com/opencatalystproject/data/oc22/"
            "is2res_total_train_val_test_lmdbs.tar.gz")

DOI = "10.1021/acscatal.2c05426"

COLUMNS = ["head_id", "relation_id", "tail_id",
           "head_text", "relation_text", "tail_text",
           "head_type", "tail_type", "source_domain", "provenance", "doi"]

_FORMULA_RE = re.compile(r"([A-Z][a-z]?)(\d*)")


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------

def _curl(url: str, dest: str) -> None:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    subprocess.run(["curl", "-sL", "-C", "-", "-o", dest, url], check=True)


def download() -> None:
    if not (os.path.exists(_META_PKL) and os.path.getsize(_META_PKL) > 1_000_000):
        _curl(_META_URL, _META_PKL)
    if not os.path.isdir(_LMDB_DIR):
        if not (os.path.exists(_TAR) and os.path.getsize(_TAR) > 100_000_000):
            _curl(_TAR_URL, _TAR)
        os.makedirs(_EXTRACT, exist_ok=True)
        with tarfile.open(_TAR) as tf:
            tf.extractall(_EXTRACT)


# ---------------------------------------------------------------------------
# IS2RE-Total relaxed energies  (final state only — never a trajectory frame)
# ---------------------------------------------------------------------------

def read_is2re() -> dict[int, dict]:
    import lmdb

    out: dict[int, dict] = {}
    for split in sorted(os.listdir(_LMDB_DIR)):
        d = os.path.join(_LMDB_DIR, split)
        if not os.path.isdir(d):
            continue
        for f in sorted(glob.glob(os.path.join(d, "*.lmdb"))):
            env = lmdb.open(f, subdir=False, readonly=True, lock=False, readahead=False)
            with env.begin() as txn:
                for key, val in txn.cursor():
                    obj = pickle.loads(val)
                    if not hasattr(obj, "__dict__"):
                        continue          # the per-file b'length' bookkeeping key
                    o = obj.__dict__
                    y = o.get("y_relaxed")       # test splits ship no label
                    out[int(o["sid"])] = {
                        "y": float(y) if y is not None else None,
                        "natoms": int(o["natoms"]),
                        "split": split,
                    }
            env.close()
    return out


# ---------------------------------------------------------------------------
# Binning — quintiles of this KG's own distribution
# ---------------------------------------------------------------------------

def _sig(x: float) -> str:
    if x == 0:
        return "0"
    a = abs(x)
    d = 2 if a >= 10 else (3 if a >= 1 else 4)
    return f"{x:.{d}g}".replace("+", "").replace("e0", "e")


def quantile_bins(values: np.ndarray, prop: str, unit: str, n: int = 5):
    """Map each value to (bin_id, bin_text) using n quantile bins.

    The id keeps the SIGN of every edge ('neg' token) — a bare [^a-z0-9] squash
    would collide bin:x_-3_-1 with bin:x_3_1.
    """
    v = np.asarray(values, dtype=float)
    finite = v[np.isfinite(v)]
    edges = np.unique(np.quantile(finite, np.linspace(0, 1, n + 1)))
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
        slug = re.sub(r"[^a-z0-9]+", "_",
                      f"{lo}_{hi}".lower().replace("-", "neg")).strip("_")
        ids.append(f"bin:{prop}_{slug}_{uslug}")
        if lo == "min":
            texts.append(f"{pretty} below {hi} {unit}")
        elif hi == "max":
            texts.append(f"{pretty} above {lo} {unit}")
        else:
            texts.append(f"{pretty} {lo} to {hi} {unit}")
    print(f"  [bins] {prop} ({unit}) quintile edges: "
          + ", ".join(_sig(e) for e in np.quantile(finite, np.linspace(0, 1, n + 1))))
    return ids, texts


# ---------------------------------------------------------------------------
# id helpers + injectivity guard
# ---------------------------------------------------------------------------

class IdMap:
    """Deterministic surface-form -> id map that ASSERTS injectivity.

    Two DIFFERENT source strings mapping onto one id is the exact failure mode
    that silently merged entities elsewhere in this corpus (%g-truncated int64
    hashes; SMILES slugs collapsing CC(=C)C and CC(C)C).  We refuse to build a
    KG in which that has happened.
    """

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
    """(2, 2, -1) -> '2_2_n1'.  Never let a slug drop the minus sign."""
    return "_".join(("n" + str(-int(x))) if int(x) < 0 else str(int(x)) for x in mi)


def _elements(formula: str) -> list[str]:
    out: list[str] = []
    for sym, _ in _FORMULA_RE.findall(str(formula)):
        if sym and sym not in out:
            out.append(sym)
    return out


def _coverage(nads: int) -> tuple[str, str]:
    if nads == 0:
        return "clean_surface", "clean surface (no adsorbate)"
    if nads <= 4:
        return f"coverage_{nads}_adsorbate", f"{nads} adsorbate(s) on surface"
    return "coverage_5plus_adsorbate", "5 or more adsorbates on surface"


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def parse() -> pd.DataFrame:
    meta: dict[int, dict] = pickle.load(open(_META_PKL, "rb"))
    energy = read_is2re()
    print(f"  [oc22] metadata systems={len(meta):,}  IS2RE records={len(energy):,}  "
          f"with y_relaxed={sum(v['y'] is not None for v in energy.values()):,}")

    sids = sorted(meta)                      # deterministic order, no subsampling needed

    # ---- derived intensive quantities -------------------------------------
    epa = np.full(len(sids), np.nan)
    eads = np.full(len(sids), np.nan)
    for i, sid in enumerate(sids):
        e = energy.get(sid)
        if e is None or e["y"] is None:
            continue
        epa[i] = e["y"] / e["natoms"]
        m = meta[sid]
        nads = int(m.get("nads") or 0)
        slab = m.get("slab_sid")
        if nads > 0 and slab is not None:
            es = energy.get(int(slab))
            if es is not None and es["y"] is not None:
                eads[i] = (e["y"] - es["y"]) / nads

    epa_id, epa_tx = quantile_bins(epa, "relaxed_energy_per_atom", "eV/atom")
    ads_id, ads_tx = quantile_bins(eads, "adsorption_energy", "eV")
    print(f"  [oc22] energy/atom on {int(np.isfinite(epa).sum()):,} systems; "
          f"slab-referenced adsorption energy on {int(np.isfinite(eads).sum()):,}")

    id_mat = IdMap("bulk material", "mat")
    id_mol = IdMap("adsorbate", "mol")
    id_elem = IdMap("element", "elem")
    id_facet = IdMap("miller index", "class")
    id_chemsys = IdMap("chemical system", "class")
    id_samp = IdMap("system", "samp")

    rows: list[tuple] = []

    def emit(hid, htext, htype, rid, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rid, tid, htext, rtext, ttext, htype, ttype, _KG, prov, DOI))

    seen_mat: set[str] = set()
    seen_mol: set[str] = set()

    for i, sid in enumerate(sids):
        m = meta[sid]
        prov = f"oc22#sid:{sid}"
        traj = m.get("traj_id")
        s_id = id_samp(sid, f"oc22_{sid}")
        s_tx = str(traj) if traj else f"OC22 system {sid}"

        # --- bulk material -------------------------------------------------
        bulk = m.get("bulk_id")
        if bulk:
            b_id = id_mat(bulk, str(bulk).strip().lower())
            b_tx = str(m.get("bulk_symbols") or bulk)
            emit(s_id, s_tx, "Sample", "derived_from_bulk", "derived from bulk",
                 b_id, b_tx, "Material", prov)
            if b_id not in seen_mat:
                seen_mat.add(b_id)
                els = _elements(m.get("bulk_symbols") or "")
                for e in els:
                    emit(b_id, b_tx, "Material", "contains_element", "contains element",
                         id_elem(e, e.lower()), e, "Element", prov)
                if els:
                    key = "-".join(sorted(els))
                    emit(b_id, b_tx, "Material", "in_chemical_system", "in chemical system",
                         id_chemsys(key, "chemsys_" + key.lower()),
                         f"{key} chemical system", "Class", prov)

        # --- facet ---------------------------------------------------------
        mi = m.get("miller_index")
        if mi is not None:
            emit(s_id, s_tx, "Sample", "has_miller_index", "has miller index",
                 id_facet(tuple(mi), "miller_" + _miller_slug(mi)),
                 "(" + " ".join(str(int(x)) for x in mi) + ") facet", "Class", prov)

        # --- adsorbate + coverage -----------------------------------------
        nads = int(m.get("nads") or 0)
        ads = m.get("ads_symbols")
        if nads > 0 and ads:
            a_id = id_mol(ads, str(ads).strip().lower())
            emit(s_id, s_tx, "Sample", "has_adsorbate", "has adsorbate",
                 a_id, str(ads), "Molecule", prov)
            if a_id not in seen_mol:
                seen_mol.add(a_id)
                for e in _elements(ads):
                    emit(a_id, str(ads), "Molecule", "contains_element", "contains element",
                         id_elem(e, e.lower()), e, "Element", prov)
        cov_slug, cov_tx = _coverage(nads)
        emit(s_id, s_tx, "Sample", "has_adsorbate_coverage", "has adsorbate coverage",
             f"class:{cov_slug}", cov_tx, "Class", prov)

        # --- link the adsorbate system to its own clean slab ---------------
        slab = m.get("slab_sid")
        if nads > 0 and slab is not None and int(slab) in meta and int(slab) != sid:
            st = meta[int(slab)].get("traj_id")
            emit(s_id, s_tx, "Sample", "on_clean_surface", "on clean surface",
                 f"samp:oc22_{int(slab)}",
                 str(st) if st else f"OC22 system {int(slab)}", "Sample", prov)

        # --- energies (IS2RE relaxed end point only) -----------------------
        if epa_id[i] is not None:
            emit(s_id, s_tx, "Sample", "has_relaxed_energy_per_atom",
                 "has relaxed energy per atom", epa_id[i], epa_tx[i], "Bin", prov)
        if ads_id[i] is not None:
            emit(s_id, s_tx, "Sample", "has_adsorption_energy", "has adsorption energy",
                 ads_id[i], ads_tx[i], "Bin", prov)

    out = pd.DataFrame(rows, columns=COLUMNS)
    out = out.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    out = out[out.head_id != out.tail_id].reset_index(drop=True)

    # one surface form per id, everywhere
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


def harvest_oc22() -> None:
    download()
    df = parse()
    assert len(df) > 0
    ent, rel = _write(df)
    print(f"[oc22] triples={len(df):,}  entities={len(ent):,}  relations={len(rel)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_oc22()
