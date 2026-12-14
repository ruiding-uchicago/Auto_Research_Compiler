"""Phase-0 harvester — Open Materials 2024 (OMat24) inorganic-materials KG (id="omat24").

Source
------
OMat24, FAIR Chemistry / Meta.
  docs  : https://github.com/facebookresearch/fairchem/blob/main/docs/inorganic_materials/datasets/omat24.md
  paper : Barroso-Luque, Shuaibi, Fu, Wood, Dzamba, Gao, Rizvi, Zitnick, Ulissi,
          "Open Materials 2024 (OMat24) Inorganic Materials Dataset and Models",
          arXiv:2410.12771 (2024)
  seeds : structures are generated from Alexandria (Schmidt et al., Adv. Mater.
          2023, 10.1002/adma.202210788) — hence the `agm*` parent ids.

LICENSE (read, not assumed) — the dataset doc states verbatim:
    "The OMat24 dataset is licensed under a Creative Commons Attribution 4.0
     License."   (https://creativecommons.org/licenses/by/4.0/legalcode)
=> CC-BY-4.0.

*** WHY ONLY ONE OF THE ELEVEN SUBDATASETS IS USED (the harvest conventions sections 5 & 6) ***
OMat24 ships 11 subdatasets.  Ten of them — `rattled-300/500/1000`, their
`-subsampled` twins, and the four `aimd-from-PBE-*` sets — are *non-equilibrium
snapshots*: randomly displaced structures and ab-initio-MD frames.  They have no
relaxed end state at all, so every row is exactly the kind of near-duplicate
trajectory frame harvest conventions section 5 forbids emitting one triple per.  Turning them
into triples would manufacture ~2M rows of fake independence out of ~150k real
materials.  They are therefore deliberately NOT harvested.

Only **`rattled-relax`** contains structural relaxations (`task_type ==
"Structure Optimization"`).  We read its 95,206 optimisation frames and collapse
them to the RELAXED END POINT of each parent structure — the minimum-energy
frame per `parent_id` — giving exactly **34,915 materials, one energy each**.
95,206 - 34,915 = 60,291 intermediate frames are discarded by design.

Split used
----------
The **val** split of `rattled-relax` (294 MB).  OMat24's val split is a random,
Matbench-Discovery-compliant hold-out produced by the same generation pipeline as
train, so it is a representative sample rather than a biased slice; its 95,206
frames / 34,915 materials are within a few percent of the train subdataset's
99,968 structures.  `SPLIT = "train"` below switches to the 12 GB train tarball
if a larger draw is ever wanted.

Raw files (exact download commands)
-----------------------------------
    cd data/raw/omat24
    curl -sL -O https://dl.fbaipublicfiles.com/opencatalystproject/data/omat/241220/omat/val/rattled-relax.tar.gz
    tar -xzf rattled-relax.tar.gz          # -> rattled-relax/data.aselmdb (294 MB)

Reading `.aselmdb` needs the `ase-db-backends` package (`pip install
ase-db-backends`); it registers the LMDB backend behind `ase.db.connect`.

Structural vocabulary — the one real modelling decision here
------------------------------------------------------------
Each row carries `prototype_label` and `parent_prototype_label`, AFLOW
protostructure strings of the form

    ABC_aP6_2_i_i_i:B-F-I
    ^anon ^Pearson ^spacegroup ^Wyckoff  ^elements

Neither is usable as a class node as-is: `prototype_label` describes the RATTLED
geometry (almost everything collapses to P1) and `parent_prototype_label` is
34,863-valued over 34,915 materials — a near-bijection, i.e. a fake relation that
would give every material its own private "class".  We therefore **strip the
element list** and use the AFLOW prototype proper, `ABC_aP6_2_i_i_i`, which is
**5,491-valued (mean 6.4 materials per prototype)** and is a genuine structural
equivalence class.  Its three components are also emitted separately as
anonymous formula (993 values), Pearson symbol (373) and space group (153).

The space group is taken from the prototype label, NOT from the `spg<N>` token in
`parent_id`: the latter is the Alexandria *seed's* space group and disagrees with
the structure actually present (e.g. `agm001018098_ABC_8086_spg12` carries
`ABC_aP6_2_...`, and aP6 is triclinic, not the monoclinic 12).

Energies
--------
`energy` is the DFT (PBE/PBE+U) total energy of the relaxed structure; it is
extensive, so we bin **energy per atom**.  `energy_corrected_mp2020` is the same
quantity under the Materials-Project 2020 compatibility correction, which makes
it comparable with MP/OQMD/JARVIS formation energetics; it is absent for 1,079 of
the 34,915 materials (anion/GGA+U corrections not applicable) and those simply
get no `has_mp2020_corrected_energy_per_atom` edge — never a fabricated value.

NB these are relaxed *rattled* protostructures, not certified global ground
states, so `has_relaxed_energy_per_atom` means "relaxed energy of this
protostructure", not "formation energy of this composition".

Binning
-------
Both energies are binned by **quintiles of this KG's own distribution**.
Quantiles rather than physical decades: a PBE total energy per atom has no
canonical breakpoints and the distribution has a long positive tail (max
+49 eV/atom from a handful of pathological rattles) that fixed edges would
either swallow or explode.

provenance / year / doi
-----------------------
provenance = "omat24#<parent_id>".  `doi` is left "" — OMat24's canonical
reference is an arXiv preprint (arXiv:2410.12771) with no registered DOI, and
inventing one is forbidden.  There is no per-material year, so `year` is omitted.

Run:
    python -m data_pipeline.harvest_omat24
"""
from __future__ import annotations

import os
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

_KG = "omat24"
SPLIT = "val"                 # "train" pulls the 12 GB tarball instead
SUBSET = "rattled-relax"      # the ONLY subdataset containing relaxations
_STAMP = {"val": "241220", "train": "241018"}

_RAW_DIR = os.path.join(RAW, _KG)
_SUB_DIR = os.path.join(_RAW_DIR, SUBSET)
_ASELMDB = os.path.join(_SUB_DIR, "data.aselmdb")
_TAR = os.path.join(_RAW_DIR, f"{SUBSET}.tar.gz")
_OUT_DIR = os.path.join(PROC, _KG)

_URL = (f"https://dl.fbaipublicfiles.com/opencatalystproject/data/omat/"
        f"{_STAMP[SPLIT]}/omat/{SPLIT}/{SUBSET}.tar.gz")

COLUMNS = ["head_id", "relation_id", "tail_id",
           "head_text", "relation_text", "tail_text",
           "head_type", "tail_type", "source_domain", "provenance", "doi"]

_ELEM_RE = re.compile(r"[A-Z][a-z]?")


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------

def download() -> None:
    if os.path.exists(_ASELMDB):
        return
    os.makedirs(_RAW_DIR, exist_ok=True)
    if not os.path.exists(_TAR):
        subprocess.run(["curl", "-sL", "-C", "-", "-o", _TAR, _URL], check=True)
    with tarfile.open(_TAR) as tf:
        tf.extractall(_RAW_DIR)


# ---------------------------------------------------------------------------
# Relaxation frames -> ONE relaxed end point per parent material
# ---------------------------------------------------------------------------

def read_relaxed() -> dict[str, dict]:
    """Minimum-energy frame per `parent_id` = the relaxed end point.

    This is the whole trajectory-collapse step: 95,206 optimisation frames in,
    34,915 materials out.  Nothing downstream ever sees an intermediate frame.
    """
    from ase.db import connect

    db = connect(_ASELMDB)
    best: dict[str, dict] = {}
    frames = 0
    for row in db.select():
        d = row.data
        frames += 1
        pid = str(d["parent_id"])
        natoms = int(row.natoms)
        epa = float(row.energy) / natoms
        cur = best.get(pid)
        if cur is not None and cur["epa"] <= epa:
            continue
        ec = d.get("energy_corrected_mp2020")
        best[pid] = {
            "epa": epa,
            "ec_pa": (float(ec) / natoms) if ec is not None else None,
            "natoms": natoms,
            "proto": str(d.get("parent_prototype_label") or ""),
            "elements": str(d.get("elements") or ""),
            "comp": str(d.get("composition_reduced") or ""),
        }
    print(f"  [omat24] {frames:,} relaxation frames -> {len(best):,} relaxed materials "
          f"({frames - len(best):,} intermediate frames discarded)")
    return best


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
    v = np.asarray([np.nan if x is None else x for x in values], dtype=float)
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
        # keep the sign: a bare [^a-z0-9] squash collides -5..-1 with 5..1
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
    """Surface form -> id, ASSERTING that the map is injective.

    Guards the failure mode that has already bitten this corpus twice: a slug
    function quietly merging two distinct source entities into one node.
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


def _split_proto(label: str):
    """'ABC_aP6_2_i_i_i:B-F-I' -> ('ABC_aP6_2_i_i_i', 'ABC', 'aP6', '2').

    The element suffix is dropped on purpose — with it the label is a
    near-bijection with the material and carries no class information.
    """
    if not label or ":" not in label:
        return None
    core = label.split(":", 1)[0]
    parts = core.split("_")
    if len(parts) < 3:
        return None
    return core, parts[0], parts[1], parts[2]


def _pretty_comp(comp: str) -> str:
    return comp.replace(" ", "").replace("1", "") or comp


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def parse() -> pd.DataFrame:
    best = read_relaxed()
    pids = sorted(best)

    epa_id, epa_tx = quantile_bins([best[p]["epa"] for p in pids],
                                   "relaxed_energy_per_atom", "eV/atom")
    ec_id, ec_tx = quantile_bins([best[p]["ec_pa"] for p in pids],
                                 "mp2020_corrected_energy_per_atom", "eV/atom")
    print(f"  [omat24] mp2020-corrected energy present on "
          f"{sum(x is not None for x in ec_id):,}/{len(pids):,} materials")

    id_mat = IdMap("material", "mat")
    id_elem = IdMap("element", "elem")
    id_proto = IdMap("AFLOW prototype", "class")
    id_pear = IdMap("Pearson symbol", "class")
    id_spg = IdMap("space group", "class")
    id_anon = IdMap("anonymous formula", "class")
    id_chem = IdMap("chemical system", "class")

    rows: list[tuple] = []

    def emit(hid, htext, rid, rtext, tid, ttext, htype, ttype, prov):
        rows.append((hid, rid, tid, htext, rtext, ttext, htype, ttype, _KG, prov, ""))

    n_noproto = 0
    for i, pid in enumerate(pids):
        b = best[pid]
        agm = pid.split("_")[0]                     # Alexandria seed id, 1:1 with parent_id
        m_id = id_mat(pid, agm.lower())
        m_tx = _pretty_comp(b["comp"]) or agm
        prov = f"omat24#{pid}"

        els = []
        for e in _ELEM_RE.findall(b["elements"]):
            if e not in els:
                els.append(e)
        for e in els:
            emit(m_id, m_tx, "contains_element", "contains element",
                 id_elem(e, e.lower()), e, "Material", "Element", prov)
        if els:
            key = "-".join(sorted(els))
            emit(m_id, m_tx, "in_chemical_system", "in chemical system",
                 id_chem(key, "chemsys_" + key.lower()), f"{key} chemical system",
                 "Material", "Class", prov)

        sp = _split_proto(b["proto"])
        if sp is None:
            n_noproto += 1
        else:
            core, anon, pear, spg = sp
            emit(m_id, m_tx, "has_prototype", "has prototype",
                 id_proto(core, "proto_" + core.lower()), f"AFLOW prototype {core}",
                 "Material", "Class", prov)
            emit(m_id, m_tx, "has_stoichiometry_class", "has stoichiometry class",
                 id_anon(anon, "stoichiometry_" + anon.lower()),
                 f"{anon} stoichiometry", "Material", "Class", prov)
            emit(m_id, m_tx, "has_pearson_symbol", "has pearson symbol",
                 id_pear(pear, "pearson_" + pear.lower()), f"Pearson symbol {pear}",
                 "Material", "Class", prov)
            emit(m_id, m_tx, "has_space_group", "has space group",
                 id_spg(spg, "space_group_" + spg.lower()), f"space group {spg}",
                 "Material", "Class", prov)

        if epa_id[i] is not None:
            emit(m_id, m_tx, "has_relaxed_energy_per_atom", "has relaxed energy per atom",
                 epa_id[i], epa_tx[i], "Material", "Bin", prov)
        if ec_id[i] is not None:
            emit(m_id, m_tx, "has_mp2020_corrected_energy_per_atom",
                 "has mp2020 corrected energy per atom",
                 ec_id[i], ec_tx[i], "Material", "Bin", prov)

    if n_noproto:
        print(f"  [omat24] {n_noproto:,} materials had no parsable prototype label")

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


def harvest_omat24() -> None:
    download()
    df = parse()
    assert len(df) > 0
    ent, rel = _write(df)
    print(f"[omat24] triples={len(df):,}  entities={len(ent):,}  relations={len(rel)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_omat24()
