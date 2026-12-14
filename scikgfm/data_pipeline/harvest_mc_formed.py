"""Phase 0 harvest — FORMED: excited-state properties of organic molecules for
singlet fission (id="mc_formed").

Source
------
"Inverse design of singlet fission materials with uncertainty-controlled genetic
optimization" (Laboratory for Computational Molecular Design, EPFL).

    Materials Cloud Archive record  hacw9-yzc96
    https://archive.materialscloud.org/records/hacw9-yzc96
    DOI (record)  10.24435/materialscloud:yn-vz
    published     2024-07-04
    retrieved_at  2026-07-18

Download (the 121 MB property table; the ~460 MB of raw TD-DFT output archives
are not needed):

    mkdir -p data/raw/mc_formed
    curl -L -o data/raw/mc_formed/Data_FORMED.csv \
      "https://archive.materialscloud.org/records/hacw9-yzc96/files/Data_FORMED.csv"

License
-------
CC-BY-4.0.  VERIFIED from the Archive REST API record metadata,
    GET https://archive.materialscloud.org/api/records/hacw9-yzc96
    metadata.rights = [{"id": "cc-by-4.0",
                        "title": {"en": "Creative Commons Attribution 4.0 International"}}]

INDEPENDENT CAMPAIGN — evidence
-------------------------------
116,687 organic molecules, each with a full TD-DFT excited-state manifold: the
first five singlet and five triplet vertical excitation energies, their
oscillator strengths, their electron-hole separation distances, and the frontier
orbital energies — plus a 156-column structural fingerprint counting functional
groups and ring memberships.  This is an excited-state campaign: the observables
are S_n / T_n energies and exciton sizes, not ground-state thermochemistry, and
nothing else in this corpus carries them.  Its purpose is singlet fission, whose
selection rules are *relations between* excited states (E(S1) ~ 2 E(T1) for the
fission step; E(T2) > 2 E(T1) to suppress triplet-triplet annihilation) — so the
graph encodes those derived criteria as first-class edges.

Provenance note: the molecule identifiers are CSD-style refcodes (CONFAM,
MOTZUQ, ...), i.e. the SET of molecules descends from experimental crystal
structure repositories; the EXCITED-STATE NUMBERS are this campaign's own TD-DFT.
The record's own text does not state the functional/basis for the FORMED table,
so NO `used_method` edge is emitted — inventing "TD-DFT/wB97X-D" here would be
fabricated metadata.  The condition that IS documented, and the one that
actually matters, is which electronic state each number belongs to, and that is
reified.

SUBSAMPLING (harvest conventions section 6, ~2M per-KG cap)
-----------------------------------------------------
The full table would emit ~2.5-3.6M triples, over the cap.  We take a
DETERMINISTIC UNIFORM STRIDE of 2 over the file's native row order (rows
0, 2, 4, ...), keeping 58,344 of 116,687 molecules (50.0%).  No seed, no RNG:
re-running the script on the same file reproduces the identical subset.  A
stride is used rather than a head/tail slice because the file is ordered by
refcode and any contiguous slice would be alphabetically — hence chemically —
biased.

KG design
---------
    (mol)-[contains_functional_group]->(class:fg_<name>)   156-column fingerprint
    (mol)-[has_homo_energy|has_lumo_energy|has_homo_lumo_gap|
           has_atom_count]->(bin:...)

    REIFIED per electronic state (harvest conventions section 4) -- an excitation
    energy is meaningless without saying WHICH state it is, and
    `has_s1_energy`/`has_t1_energy`/... is exactly the relation-vocabulary
    explosion the spec forbids:
    (mol)-[has_excited_state_calculation]->(meas:<name>_s1|_t1|_t2)
    (meas)-[measures_electronic_state]->(class:state_s1|state_t1|state_t2)
    (meas)-[has_excitation_energy]->(bin:excitation_energy_...)
    (meas)-[has_oscillator_strength]->(bin:...)          singlets only
    (meas)-[has_electron_hole_distance]->(bin:...)

    DERIVED singlet-fission selection rules, computed here from the tabulated
    energies (both stated explicitly so they are auditable):
    (mol)-[has_singlet_fission_driving_force]->(class:sf_exoergic|
                                                      sf_isoergic|sf_endoergic)
        from dE = E(S1) - 2 E(T1);  exoergic if dE > +0.1 eV, endoergic if
        dE < -0.1 eV, isoergic in between (0.1 eV ~ the usual tolerance band)
    (mol)-[has_triplet_triplet_annihilation_channel]->(class:tta_suppressed|
                                                             tta_allowed)
        from E(T2) - 2 E(T1);  suppressed (desirable) when T2 lies ABOVE 2 T1

Only S1, T1 and T2 are reified, of the ten tabulated states: those three are
exactly the states the two selection rules above are written in.  S2-S5 and
T3-T5 are dropped rather than emitted as near-duplicate events.

Binning
-------
PHYSICALLY MEANINGFUL fixed edges, chosen on photophysics rather than quantiles:
  excitation energy   <1 / 1-1.5 / 1.5-2 / 2-2.5 / 2.5-3 / 3-4 / 4-5 / >5 eV
                      (the SF-optimal window is S1 ~ 2-2.5 eV with T1 ~ 1-1.25 eV,
                      so the low end is deliberately resolved finely)
  oscillator strength <0.001 (dark) / 0.001-0.01 / 0.01-0.1 / 0.1-0.5 / >0.5
  e-h distance        <1.5 / 1.5-2 / 2-2.5 / 2.5-3 / 3-4 / >4 A
                      (a Frenkel-like exciton sits below ~2 A, charge-transfer
                      character grows above ~3 A)
  HOMO                <-9 / -9..-8 / -8..-7 / -7..-6 / >-6 eV
  LUMO                <-1 / -1..0 / 0..1 / 1..2 / >2 eV
  HOMO-LUMO gap       <6 / 6-7 / 7-8 / 8-9 / 9-10 / >10 eV
  atom count          <=20 / 21-35 / 36-50 / 51-70 / >70 atoms

Trajectory data: none (vertical excitations at a single geometry).

Run:
    python -m data_pipeline.harvest_mc_formed
"""
from __future__ import annotations

import os
import re

import numpy as np
import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "mc_formed")
PROC = os.path.join(DATA_ROOT, "processed", "mc_formed")
CSV = os.path.join(RAW, "Data_FORMED.csv")

SOURCE_DOMAIN = "mc_formed"
DOI = "10.24435/materialscloud:yn-vz"
YEAR = "2024"

STRIDE = 2          # deterministic uniform subsample; see the docstring


def _norm(s) -> str:
    s = re.sub(r"\s+", "_", str(s).strip().lower())
    return re.sub(r"[^a-z0-9_.+()/\-]", "", s)


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _fixed_bin(v, prop, edges, labels):
    if v is None:
        return None
    i = int(np.searchsorted(np.asarray(edges, dtype=float), v, side="right"))
    lo = "min" if i == 0 else str(edges[i - 1])
    hi = "inf" if i == len(edges) else str(edges[i])
    bid = f"{prop}_{lo}_{hi}".replace(".", "p").replace("-", "m")
    return bid, labels[i]


_EXC = ([1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0],
        ["<1 eV", "1-1.5 eV", "1.5-2 eV", "2-2.5 eV", "2.5-3 eV", "3-4 eV",
         "4-5 eV", ">5 eV"])
_OSC = ([0.001, 0.01, 0.1, 0.5],
        ["<0.001 (dark)", "0.001-0.01", "0.01-0.1", "0.1-0.5", ">0.5"])
_EHD = ([1.5, 2.0, 2.5, 3.0, 4.0],
        ["<1.5 A", "1.5-2 A", "2-2.5 A", "2.5-3 A", "3-4 A", ">4 A"])
_HOMO = ([-9.0, -8.0, -7.0, -6.0],
         ["<-9 eV", "-9 to -8 eV", "-8 to -7 eV", "-7 to -6 eV", ">-6 eV"])
_LUMO = ([-1.0, 0.0, 1.0, 2.0],
         ["<-1 eV", "-1 to 0 eV", "0 to 1 eV", "1 to 2 eV", ">2 eV"])
_GAP = ([6.0, 7.0, 8.0, 9.0, 10.0],
        ["<6 eV", "6-7 eV", "7-8 eV", "8-9 eV", "9-10 eV", ">10 eV"])
_NAT = ([20, 35, 50, 70],
        ["<=20 atoms", "21-35 atoms", "36-50 atoms", "51-70 atoms", ">70 atoms"])

# (event suffix, state label, energy column, e-h distance column, oscillator column)
STATES = [
    ("s1", "S1", "S1_exc", "S1_ehdist", "S1_osc"),
    ("t1", "T1", "T1_exc", "T1_ehdist", None),
    ("t2", "T2", "T2_exc", "T2_ehdist", None),
]

PROP_COLS = ["name", "S1_exc", "T1_exc", "T2_exc", "S1_ehdist", "T1_ehdist",
             "T2_ehdist", "S1_osc", "HOMO", "LUMO", "gap", "natoms",
             "Canonical_Smiles"]


def _fg_columns(path: str) -> list[str]:
    """The 156 fingerprint columns: everything strictly between `natoms` and
    `NO_FG_DETECTED` in the header."""
    cols = list(pd.read_csv(path, nrows=0).columns)
    return cols[cols.index("natoms") + 1: cols.index("NO_FG_DETECTED")]


def build_triples(d: pd.DataFrame, fg_cols: list[str]) -> pd.DataFrame:
    rows: list[tuple] = []

    def emit(hid, htext, htype, rel, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rel, tid, htext, rtext, ttext, htype, ttype,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    # Precompute the class id for each fingerprint column and PROVE the mapping
    # is injective -- several of these names differ only in punctuation that
    # _norm strips (e.g. the base/acid carboxylate pair), and a collision would
    # silently merge two chemically different groups into one node.
    fg_ids = {c: f"class:fg_{_norm(c)}" for c in fg_cols}
    if len(set(fg_ids.values())) != len(fg_ids):
        seen, clash = {}, []
        for c, i in fg_ids.items():
            if i in seen:
                clash.append((seen[i], c, i))
            seen[i] = c
        raise AssertionError(f"functional-group ids collide after normalization: {clash[:5]}")

    for rec in d.to_dict("records"):
        name = str(rec["name"]).strip()
        hid = f"mol:{_norm(name)}"
        smi = rec.get("Canonical_Smiles")
        smi = str(smi).strip() if isinstance(smi, str) and str(smi).strip() else ""
        htext = f"{name} ({smi})" if smi else name
        prov = f"mc_formed#{name}"
        MOL = "Molecule"

        for c in fg_cols:
            v = _num(rec.get(c))
            if v is not None and v > 0:
                emit(hid, htext, MOL, "contains_functional_group",
                     "contains functional group", fg_ids[c], c.replace("_", " "),
                     "Class", prov)

        for col, rel, rtext, prefix, spec in [
            ("HOMO", "has_homo_energy", "has homo energy", "homo", _HOMO),
            ("LUMO", "has_lumo_energy", "has lumo energy", "lumo", _LUMO),
            ("gap", "has_homo_lumo_gap", "has homo lumo gap", "homo_lumo_gap", _GAP),
            ("natoms", "has_atom_count", "has atom count", "atom_count", _NAT),
        ]:
            b = _fixed_bin(_num(rec.get(col)), prefix, *spec)
            if b:
                emit(hid, htext, MOL, rel, rtext, f"bin:{b[0]}", b[1], "Bin", prov)

        for suf, label, c_e, c_d, c_o in STATES:
            e = _num(rec.get(c_e))
            if e is None:
                continue
            ev = f"meas:{_norm(name)}_{suf}"
            evtext = f"{name} {label} vertical excitation"
            emit(hid, htext, MOL, "has_excited_state_calculation",
                 "has excited state calculation", ev, evtext, "Calculation", prov)
            emit(ev, evtext, "Calculation", "measures_electronic_state",
                 "measures electronic state", f"class:state_{suf}",
                 f"{label} state", "Class", prov)
            b = _fixed_bin(e, "excitation_energy", *_EXC)
            if b:
                emit(ev, evtext, "Calculation", "has_excitation_energy",
                     "has excitation energy", f"bin:{b[0]}", b[1], "Bin", prov)
            b = _fixed_bin(_num(rec.get(c_d)), "electron_hole_distance", *_EHD)
            if b:
                emit(ev, evtext, "Calculation", "has_electron_hole_distance",
                     "has electron hole distance", f"bin:{b[0]}", b[1], "Bin", prov)
            if c_o:
                b = _fixed_bin(_num(rec.get(c_o)), "oscillator_strength", *_OSC)
                if b:
                    emit(ev, evtext, "Calculation", "has_oscillator_strength",
                         "has oscillator strength", f"bin:{b[0]}", b[1], "Bin", prov)

        # ---- derived singlet-fission selection rules ----
        s1, t1, t2 = (_num(rec.get("S1_exc")), _num(rec.get("T1_exc")),
                      _num(rec.get("T2_exc")))
        if s1 is not None and t1 is not None:
            de = s1 - 2.0 * t1
            lab, txt = (("sf_exoergic", "exoergic singlet fission (S1 - 2 T1 > +0.1 eV)")
                        if de > 0.1 else
                        ("sf_endoergic", "endoergic singlet fission (S1 - 2 T1 < -0.1 eV)")
                        if de < -0.1 else
                        ("sf_isoergic", "isoergic singlet fission (|S1 - 2 T1| <= 0.1 eV)"))
            emit(hid, htext, MOL, "has_singlet_fission_driving_force",
                 "has singlet fission driving force", f"class:{lab}", txt, "Class", prov)
        if t1 is not None and t2 is not None:
            lab, txt = (("tta_suppressed",
                         "triplet-triplet annihilation suppressed (T2 > 2 T1)")
                        if (t2 - 2.0 * t1) > 0 else
                        ("tta_allowed",
                         "triplet-triplet annihilation channel open (T2 <= 2 T1)"))
            emit(hid, htext, MOL, "has_triplet_triplet_annihilation_channel",
                 "has triplet triplet annihilation channel", f"class:{lab}", txt,
                 "Class", prov)

    df = pd.DataFrame(rows, columns=COLUMNS + ["year", "doi"])
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    return df


def assert_ids_injective(df: pd.DataFrame) -> None:
    e = pd.concat([
        df[["head_id", "head_text", "head_type"]].rename(
            columns={"head_id": "id", "head_text": "text", "head_type": "type"}),
        df[["tail_id", "tail_text", "tail_type"]].rename(
            columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}),
    ], ignore_index=True).drop_duplicates()
    bad = e.groupby("id").size()
    bad = bad[bad > 1]
    if len(bad):
        ex = e[e.id.isin(bad.index[:5])].sort_values("id")
        raise AssertionError(f"{len(bad)} ids carry >1 (text,type) — silent merge:\n{ex}")
    print(f"[check] id injectivity ok ({len(e):,} entities, 1 (text,type) each)")


def harvest_mc_formed() -> dict:
    if not os.path.exists(CSV):
        raise SystemExit(f"missing {CSV} — see the download command in this file's docstring")
    fg_cols = _fg_columns(CSV)
    d = pd.read_csv(CSV, usecols=PROP_COLS + fg_cols, low_memory=False)
    assert d["name"].duplicated().sum() == 0, "duplicate molecule names in Data_FORMED.csv"
    n_all = len(d)
    d = d.iloc[::STRIDE].reset_index(drop=True)
    print(f"[load] {n_all} molecules -> {len(d)} kept "
          f"(deterministic stride {STRIDE}) · {len(fg_cols)} fingerprint columns")
    df = build_triples(d, fg_cols)
    assert_ids_injective(df)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[mc_formed] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:44} {n}")
    return stats


if __name__ == "__main__":
    harvest_mc_formed()
