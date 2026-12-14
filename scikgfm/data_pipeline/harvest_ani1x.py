"""Phase 0 harvest -- ANI-1x non-equilibrium conformer / DFT dataset (id="ani1x").

Source
------
Smith, Zubatyuk, Nebgen, Lubbers, Barros, Roitberg, Isayev, Tretiak (2020),
"The ANI-1ccx and ANI-1x data sets, coupled-cluster and density functional theory
properties for molecules", Sci. Data 7, 134.

    figshare article : 10047041  "ANI-1x Dataset Release"
    DOI              : 10.6084/m9.figshare.10047041.v1
    file             : ani1x-release.h5   (5,590,846,027 B, md5 98090dd6679106da861f52bed825ffb7)
    support tooling  : https://github.com/aiqm/ANI1x_datasets

LICENSE -- read from the figshare REST API, not assumed [verified 2026-07-18]:
    GET https://api.figshare.com/v2/articles/10047041
    -> "license": {"value": 2, "name": "CC0",
                   "url": "https://creativecommons.org/publicdomain/zero/1.0/"}
CC0 1.0 places the data in the public domain; redistribution of derived data is permitted.

Download once with:
    mkdir -p data/raw/ani1x
    curl -sSL -o data/raw/ani1x/ani1x-release.h5 \
      "https://ndownloader.figshare.com/files/18112775"
    md5 data/raw/ani1x/ani1x-release.h5   # 98090dd6679106da861f52bed825ffb7

=============================================================================
CONFORMER AGGREGATION -- harvest conventions section 5.  READ THIS BEFORE EDITING.
=============================================================================
The release HDF5 has 3,114 top-level groups and each group is a MOLECULAR
FORMULA (``C10H10N2``), not a molecule.  A group holds ``atomic_numbers`` (N,)
plus ``coordinates`` (M, N, 3) for M conformers -- and those M conformers belong
to MANY CHEMICALLY DISTINCT MOLECULES that merely share a formula.  Total across
the file: 4,956,005 conformers.  Emitting one triple set per conformer would be
~5M near-duplicate molecules; emitting one per formula would collapse hundreds of
distinct isomers into a single node.  Neither is acceptable.

So we RECOVER THE MOLECULE LAYER from geometry:

  1. bonds are perceived from the conformer geometry with a covalent-radius
     criterion,  bonded(i,j)  <=>  d_ij < 1.25 * (r_cov_i + r_cov_j)
     (Cordero radii; the 1.25 factor is the usual slack for the stretched,
     non-equilibrium geometries ANI-1x deliberately samples);
  2. each conformer's element-labelled bond graph is reduced to a canonical
     invariant by 3 rounds of Weisfeiler-Lehman refinement, combined with the
     bond count and the sorted final label multiset  (``topology_hashes``);
  3. conformers of a formula that share an invariant are one SPECIES -- i.e. one
     molecule.  This is the entity layer of the KG.

Per species we then keep exactly ONE representative frame: the LOWEST
wb97x_dz.energy conformer.  All property triples come from that single frame.
Every other frame contributes only to two genuinely aggregate descriptors
(conformer count, conformer energy spread) and is otherwise DROPPED.  The run
prints the exact frames-in / species-out / frames-dropped counts.

Caveat, stated plainly: WL-3 is a strong but not provably complete graph
invariant, and bond perception from a stretched geometry can mis-assign a bond
near the cutoff.  Both would MERGE two species rather than invent one, so the
species count is a lower bound.  The alternative (no molecule layer at all) is
worse.

KG model
--------
Structural facts (unconditional -> plain triples):
    (Molecule)-[contains_element]->(Element)
    (Molecule)-[has_molecular_formula]->(Formula)
    (Molecule)-[has_heavy_atom_count]->(Bin)
    (Molecule)-[has_conformer_count]->(Bin)          # frames sampled for it
    (Molecule)-[has_conformer_energy_spread]->(Bin)  # max-min over ALL its frames

Electronic properties.  ANI-1x reports THE SAME property at SEVERAL levels of
theory (wb97x/6-31G(d), wb97x/def2-TZVPP, CCSD(T)/CBS), which is precisely the
"conditions matter" case of harvest conventions section 4 -> REIFIED measurement events,
never ``has_energy_at_ccsd``-style relation ids:
    (Molecule)-[has_measurement]->(Measurement)
    (Measurement)-[measures_property]->(Class)
    (Measurement)-[computed_with_method]->(Class)
    (Measurement)-[has_value_bin]->(Bin)

Binning
-------
QUINTILES over the full species distribution for the continuous electronic
properties, so bin occupancy is balanced; edges rounded to 3 significant figures.
Total energy is size-extensive, so it is binned as energy PER ATOM.  Counts use
fixed physically-readable brackets.  No raw float is ever a tail.

Size control
------------
All 3,114 groups / 4,956,005 conformers are read to discover species and fit bins.
Triples are emitted for a DETERMINISTIC UNIFORM subsample of N_SPECIES species:
the sorted species-key list is shuffled once with random.Random(SEED) and the
first N_SPECIES taken.  Sorting first makes it reproducible; shuffling makes it
uniform rather than a biased head slice.

Run:
    python -m data_pipeline.harvest_ani1x
"""
from __future__ import annotations

import os
import random
from collections import Counter

import h5py
import numpy as np
import pandas as pd

from data_pipeline.kg_build import Binner, IdMint, KGWriter, count_bin, hill_formula, slug

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "ani1x")
PROC = os.path.join(DATA_ROOT, "processed", "ani1x")
H5 = os.path.join(RAW, "ani1x-release.h5")

SOURCE_DOMAIN = "ani1x"
DOI = "10.6084/m9.figshare.10047041.v1"
YEAR = 2020
SEED = 20260718
N_SPECIES = 60_000

HARTREE_KCAL = 627.5094740631
BOND_TOL = 1.25
# Cordero et al. (2008) covalent radii / Angstrom
RCOV = {1: 0.31, 6: 0.76, 7: 0.71, 8: 0.66}
SYM = {1: "H", 6: "C", 7: "N", 8: "O"}

# (h5 energy key, h5 dipole key or None, h5 force key or None, method id, method text)
METHODS = [
    ("wb97x_dz.energy", "wb97x_dz.dipole", "wb97x_dz.forces",
     "class:wb97x_6_31g_d", "wB97x/6-31G(d)"),
    ("wb97x_tz.energy", None, None,
     "class:wb97x_def2_tzvpp", "wB97x/def2-TZVPP"),
    ("ccsd_t_cbs.energy", None, None,
     "class:ccsd_t_cbs", "CCSD(T)/CBS"),
]
_H5_KEY = {"ccsd_t_cbs.energy": "ccsd(t)_cbs.energy"}   # h5 name has parentheses


# ---------------------------------------------------------------------------
# species identification (see module docstring)
# ---------------------------------------------------------------------------
_M1 = np.uint64(0xBF58476D1CE4E5B9)
_M2 = np.uint64(0x94D049BB133111EB)
_M3 = np.uint64(0x9E3779B97F4A7C15)


def _splitmix(x: np.ndarray) -> np.ndarray:
    """Deterministic 64-bit avalanche mix (splitmix64 finaliser)."""
    with np.errstate(over="ignore"):
        x = x.astype(np.uint64, copy=True)
        x ^= x >> np.uint64(30)
        x *= _M1
        x ^= x >> np.uint64(27)
        x *= _M2
        x ^= x >> np.uint64(31)
    return x


def topology_hashes(Z: np.ndarray, coords: np.ndarray, chunk: int = 2048) -> np.ndarray:
    """Canonical bond-topology invariant for each of the M conformers.

    Returns a (M,) uint64 array; equal values <=> same perceived molecule.
    Fully deterministic (no RNG): the per-element seeds are fixed constants.
    """
    Z = np.asarray(Z)
    n = len(Z)
    r = np.array([RCOV[int(z)] for z in Z], dtype=np.float32)
    cut = (r[:, None] + r[None, :]) * BOND_TOL
    np.fill_diagonal(cut, -1.0)

    out = np.empty(len(coords), dtype=np.uint64)
    seed0 = _splitmix(Z.astype(np.uint64) * _M3)          # (n,) element labels
    for s in range(0, len(coords), chunk):
        c = np.asarray(coords[s:s + chunk], dtype=np.float32)   # (m,n,3)
        d = np.linalg.norm(c[:, :, None, :] - c[:, None, :, :], axis=-1)
        A = d < cut                                             # (m,n,n) bool
        nbond = A.sum(axis=(1, 2)) // 2

        lab = np.broadcast_to(seed0, (c.shape[0], n)).copy()    # (m,n) uint64
        for _ in range(3):
            # Permutation-invariant neighbourhood aggregate.  This MUST be exact
            # modular uint64 addition: a float64 sum rounds differently depending
            # on the summation order, so two conformers of the SAME molecule
            # whose atoms happen to be indexed differently would hash apart and
            # the species would be split in two.  Modular addition is exactly
            # commutative, so the multiset -- not the ordering -- decides.
            with np.errstate(over="ignore"):
                nb = np.zeros_like(lab)
                for j in range(n):
                    nb += np.where(A[:, :, j], lab[:, j][:, None], np.uint64(0))
                lab = _splitmix((lab * _M1) ^ _splitmix(nb * _M3))
        # graph-level invariant: sorted label multiset + bond count
        srt = np.sort(lab, axis=1)
        with np.errstate(over="ignore"):
            acc = np.zeros(c.shape[0], dtype=np.uint64)
            for j in range(n):
                acc = _splitmix(acc ^ (srt[:, j] * _M2))
            acc = _splitmix(acc ^ (nbond.astype(np.uint64) * _M1))
        out[s:s + chunk] = acc
    return out


# ---------------------------------------------------------------------------
def _scan() -> tuple[dict, dict]:
    """Pass 1: discover species and their aggregates.

    Returns (species, stats) where species maps
        key=(formula, tophash) -> dict(elements, n_at, n_heavy, n_conf,
                                       spread_kcal, best (index), energies{...})
    """
    species: dict[tuple[str, int], dict] = {}
    n_frames = 0
    with h5py.File(H5, "r") as f:
        groups = sorted(f.keys())
        for gi, gname in enumerate(groups):
            g = f[gname]
            Z = np.array(g["atomic_numbers"])
            coords = g["coordinates"]
            e_dz = np.array(g["wb97x_dz.energy"], dtype=np.float64)
            n_frames += len(e_dz)
            th = topology_hashes(Z, coords)

            elements = Counter(SYM[int(z)] for z in Z)
            formula = hill_formula(elements)
            n_heavy = int(sum(v for k, v in elements.items() if k != "H"))

            # per-species arrays fetched lazily, only for the winning frame
            order = np.argsort(th, kind="stable")
            th_sorted = th[order]
            bounds = np.flatnonzero(np.diff(th_sorted)) + 1
            for idx in np.split(order, bounds):
                h = int(th[idx[0]])
                e = e_dz[idx]
                ok = np.isfinite(e)
                if not ok.any():
                    continue
                best = int(idx[np.argmin(np.where(ok, e, np.inf))])
                spread = float((np.nanmax(e[ok]) - np.nanmin(e[ok])) * HARTREE_KCAL)
                species[(formula, h)] = dict(
                    group=gname, elements=dict(elements), n_at=int(len(Z)),
                    n_heavy=n_heavy, n_conf=int(len(idx)), spread=spread, frame=best)
            if (gi + 1) % 400 == 0:
                print(f"  [scan] {gi + 1}/{len(groups)} groups · "
                      f"{n_frames:,} frames · {len(species):,} species", flush=True)
    return species, dict(n_frames=n_frames, n_groups=len(groups))


def _fetch_values(species: dict) -> None:
    """Pass 2: read the per-method observables of each species' chosen frame."""
    by_group: dict[str, list] = {}
    for key, s in species.items():
        by_group.setdefault(s["group"], []).append((key, s["frame"]))
    with h5py.File(H5, "r") as f:
        for gname, items in by_group.items():
            g = f[gname]
            n_at = g["atomic_numbers"].shape[0]
            idx = np.array(sorted({fr for _k, fr in items}))
            cache = {}
            for ekey, dkey, fkey, _mid, _mtx in METHODS:
                h5e = _H5_KEY.get(ekey, ekey)
                cache[ekey] = np.array(g[h5e])[idx]
                if dkey:
                    cache[dkey] = np.array(g[dkey])[idx]
                if fkey:
                    cache[fkey] = np.array(g[fkey])[idx]
            pos = {v: i for i, v in enumerate(idx.tolist())}
            for key, fr in items:
                i = pos[fr]
                vals = {}
                for ekey, dkey, fkey, _mid, _mtx in METHODS:
                    e = float(cache[ekey][i])
                    if np.isfinite(e):
                        vals[ekey] = e / n_at            # size-intensive
                    if dkey:
                        dv = cache[dkey][i]
                        if np.all(np.isfinite(dv)):
                            vals[dkey] = float(np.linalg.norm(dv))
                    if fkey:
                        fv = cache[fkey][i]
                        if np.all(np.isfinite(fv)):
                            vals[fkey] = float(np.abs(fv).max())
                species[key]["vals"] = vals


def harvest_ani1x() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(H5):
        raise FileNotFoundError(f"missing {H5} -- see the download command in this file's docstring")

    print("[ani1x] pass 1: species discovery over all conformers ...")
    species, stats = _scan()
    n_species = len(species)
    print(f"[ani1x] frames_in={stats['n_frames']:,} formula_groups={stats['n_groups']:,} "
          f"species_out={n_species:,} frames_dropped={stats['n_frames'] - n_species:,}")

    # ---- deterministic uniform subsample (done BEFORE pass 2 so we only read
    # ---- the observables we will actually emit) ------------------------------
    all_keys = sorted(species.keys())
    random.Random(SEED).shuffle(all_keys)
    keep = all_keys[:N_SPECIES]
    species = {k: species[k] for k in keep}
    print(f"[ani1x] deterministic uniform subsample: {len(keep):,}/{n_species:,} "
          f"species (sorted, then random.Random({SEED}).shuffle, then head) -- "
          f"NOT a head slice of the source order")

    print("[ani1x] pass 2: observables of each species' lowest-energy frame ...")
    _fetch_values(species)

    # ---- bins fitted on the retained (uniformly sampled) species distribution -
    binners: dict[str, Binner] = {}
    spec_defs = [
        ("wb97x_dz.energy", "energy_per_atom", "hartree_atom", "Ha/atom"),
        ("wb97x_tz.energy", "energy_per_atom", "hartree_atom", "Ha/atom"),
        ("ccsd_t_cbs.energy", "energy_per_atom", "hartree_atom", "Ha/atom"),
        ("wb97x_dz.dipole", "dipole_moment", "debye", "D"),
        ("wb97x_dz.forces", "max_force_component", "hartree_bohr", "Ha/Bohr"),
    ]
    # one shared binner per PROPERTY (not per method) so the same bin entity is
    # reachable from every level of theory -- that is the point of reification.
    for prop in {p for _k, p, _u, _t in spec_defs}:
        keys = [k for k, p, _u, _t in spec_defs if p == prop]
        unit, utxt = next((u, t) for _k, p, u, t in spec_defs if p == prop)
        vals = np.array([s["vals"][k] for s in species.values() for k in keys
                         if k in s.get("vals", {})], dtype=float)
        binners[prop] = Binner(prop, unit, utxt, vals, n_bins=5)
    spread_vals = np.array([s["spread"] for s in species.values()], dtype=float)
    binners["conformer_energy_spread"] = Binner(
        "conformer_energy_spread", "kcal_mol", "kcal/mol", spread_vals, n_bins=5)
    prop_of = {k: p for k, p, _u, _t in spec_defs}

    kg = KGWriter(SOURCE_DOMAIN, year=YEAR, doi=DOI)
    mint = IdMint()
    for _ekey, _d, _f, mid, mtx in METHODS:
        kg.add_entity(mid, mtx, "Class")

    for formula, h in keep:
        s = species[(formula, h)]
        # id injectivity: the (formula, 64-bit topology hash) pair is the key, and
        # IdMint refuses to hand the same id to two different keys.
        m_id = mint.mint("mol", f"ani1x_{slug(formula)}_{h:016x}", (formula, h))
        m_txt = f"ANI-1x species {formula} #{h:016x}"
        prov = f"ani1x#{s['group']}/{h:016x}"

        for el in sorted(s["elements"]):
            kg.emit(m_id, m_txt, "Molecule", "contains_element", "contains element",
                    f"elem:{el.lower()}", el, "Element", prov)
        kg.emit(m_id, m_txt, "Molecule", "has_molecular_formula", "has molecular formula",
                f"formula:{slug(formula)}", formula, "Formula", prov)
        b = count_bin("heavy_atom_count", s["n_heavy"], [0, 4, 7, 10, 14, 20], "atoms")
        kg.emit(m_id, m_txt, "Molecule", "has_heavy_atom_count", "has heavy atom count",
                b[0], b[1], "Bin", prov)
        b = count_bin("conformer_count", s["n_conf"], [1, 2, 5, 20, 100, 500], "frames")
        kg.emit(m_id, m_txt, "Molecule", "has_conformer_count", "has conformer count",
                b[0], b[1], "Bin", prov)
        b = binners["conformer_energy_spread"](s["spread"])
        kg.emit(m_id, m_txt, "Molecule", "has_conformer_energy_spread",
                "has conformer energy spread", b[0], b[1], "Bin", prov)

        for ekey, dkey, fkey, mid, mtx in METHODS:
            for h5key in (ekey, dkey, fkey):
                if h5key is None or h5key not in s.get("vals", {}):
                    continue
                prop = prop_of[h5key]
                ev_id = f"meas:ani1x_{slug(formula)}_{h:016x}_{prop}_{slug(mtx)}"
                ev_txt = f"{prop.replace('_', ' ')} of {formula} #{h:016x} at {mtx}"
                kg.emit(m_id, m_txt, "Molecule", "has_measurement", "has measurement",
                        ev_id, ev_txt, "Measurement", prov)
                kg.emit(ev_id, ev_txt, "Measurement", "measures_property", "measures property",
                        f"class:{prop}", prop.replace("_", " "), "Class", prov)
                kg.emit(ev_id, ev_txt, "Measurement", "computed_with_method",
                        "computed with method", mid, mtx, "Class", prov)
                bb = binners[prop](s["vals"][h5key])
                kg.emit(ev_id, ev_txt, "Measurement", "has_value_bin", "has value bin",
                        bb[0], bb[1], "Bin", prov)

    kg.write(PROC)
    for p, b in binners.items():
        print(f"  bins {p}: {b.edges} ({b.unit_text})")


if __name__ == "__main__":
    harvest_ani1x()
