"""Phase 0 harvest — NMRexp: 3.37M experimental NMR spectra text-mined from SI PDFs
(id="nmrexp").

Source
------
    Wang, Jun-Jie & Zhu, Rong,
    "NMRexp: A database of 3.37 million experimental NMR spectra"
    Zenodo record 17296666,  DOI 10.5281/zenodo.17296666
    published    2025-10-09
    retrieved_at 2026-07-18

    file used: NMRexp_10to24_1_1004.parquet  (661 MB, 3,372,987 rows)

Download (the 2.1 GB CSV twin and the 528 MB `sc_less_than_1` subset are NOT needed):

    mkdir -p data/raw/nmrexp
    curl -L -o data/raw/nmrexp/NMRexp_10to24_1_1004.parquet \
      'https://zenodo.org/api/records/17296666/files/NMRexp_10to24_1_1004.parquet/content'

License
-------
CC-BY-4.0.  VERIFIED from the Zenodo REST API record metadata,
    GET https://zenodo.org/api/records/17296666
    metadata.license = {"id": "cc-by-4.0"}
No NC and no ND clause.  CC-BY is on harvest conventions section 6's "Permitted" list.

Upstream description, quoted verbatim from the record:
    "NMRexp is an open, curated collection of 3.37 million experimental NMR records
     in organic chemistry for six nuclei (1H, 13C, 19F, 31P, 29Si, 11B), extracted
     from nearly 200,000 Supporting Information documents published between 2010
     and 2024. Manual evaluation confirmed > 99 % accuracy in metadata extraction
     (chemical shifts, multiplicities, J-couplings, solvents) and 98 % correctness
     in molecular-skeleton assignment; internal consistency tests yielded mean
     absolute errors of 0.026 ppm for 1H and 0.206 ppm for 13C chemical shifts."

INDEPENDENT OF `nmrshiftdb` — evidence, not assumption
------------------------------------------------------
`nmrshiftdb` is a hand-curated community spectral library (58k spectra, molecules
keyed by InChIKey, per-atom assigned shifts).  NMRexp is a large-scale TEXT-MINING
pipeline run over ~200k Supporting-Information PDFs: different generation process,
different provenance unit (a published paper, not a submitted spectrum), and two
orders of magnitude more records.  This harvester also keys molecules by InChIKey
so that the overlap with `nmrshiftdb` is *measurable* rather than assumed; the
measured figure is in the harvest report.  Note that a shared InChIKey is expected
and fine -- two independent sources reporting the same molecule is exactly the kind
of redundancy a KGFM should see; what would be bad is re-importing the same
*records*, which cannot happen here because the sources share no record ids.

SUBSAMPLING (harvest conventions section 6: cap ~2M triples per KG)
------------------------------------------------------------
3.37M spectra would produce roughly 25M triples.  The subsample is:

  * STRATIFIED BY NUCLEUS, not global.  A flat 4% sample would cut 29Si from 2,386
    to ~95 spectra and destroy the multi-nuclear character that distinguishes this
    source from every other NMR resource in the corpus.  Per-nucleus caps keep the
    rare nuclei whole and thin only 1H/13C/19F.
  * UNIFORM ACROSS THE FILE, never a head slice.  Within each nucleus the kept row
    indices are `numpy.linspace(0, n-1, k)` over the ORIGINAL file order.  The file
    is grouped by source paper, so evenly spaced indices sample the whole 2010-2024
    publication range; a head slice would have taken one corner of the corpus.
    linspace rather than a fixed stride avoids aliasing against any periodic
    1H/13C interleaving inside a paper.
  * DETERMINISTIC.  No RNG anywhere -- re-running reproduces the identical row set.

BINNING — physically meaningful, not quantiles
----------------------------------------------
Chemical shift: standard NMR chemical-shift regions per nucleus (alkyl / olefinic /
aromatic / carbonyl ... ), 6-9 bins each -- see `SHIFT_BINS`.  Quantiles would have
been actively wrong here: the whole point of a shift is that its ABSOLUTE position
identifies a functional group, and a quantile bin of a CDCl3-dominated corpus would
just re-encode how often chemists make aryl compounds.

Spectrometer frequency: converted to 1H-EQUIVALENT frequency before binning, i.e.
the magnet field, via freq * gamma(1H)/gamma(nucleus).  Raw MHz is not comparable
across nuclei -- a 13C spectrum at 101 MHz and a 19F spectrum at 376 MHz and a 31P
spectrum at 162 MHz are all the SAME 400 MHz instrument, and binning the raw number
would have created three unrelated "field" entities for one magnet.

J-coupling: standard coupling-constant ranges (long-range / vicinal / aromatic
ortho / geminal / trans-vinyl), 7 bins.

REIFICATION (harvest conventions section 4)
------------------------------------
A chemical shift is meaningless without its nucleus, solvent and field, so every
spectrum is a reified measurement event and NO condition is baked into a relation id
(there is no `has_1h_shift_in_cdcl3`):

    mol  --has_nmr_spectrum-------> meas:nmrexp_<row>
    meas --measured_nucleus-------> class:nucleus_1h
    meas --measured_in_solvent----> solvent:cdcl3
    meas --at_spectrometer_field--> bin:field_1h_equiv_350_450_mhz
    meas --has_shift_in_region----> bin:shift_1h_aromatic_6.5_8.5_ppm
    meas --has_multiplicity-------> class:multiplicity_dd
    meas --has_j_coupling---------> bin:j_coupling_5_8_hz
    meas --reported_in------------> pub:10.1021/acs.orglett.3c00718

ID DISCIPLINE — traps actually present in this source
-----------------------------------------------------
1. `Filename` is a DOI with the prefix/suffix `/` rewritten to `_`
   (`10.1021_acs.orglett.3c00718`).  Only the FIRST underscore is restored to `/`,
   because DOI prefixes are always `10.<digits>` and suffixes may legitimately
   contain further underscores; a global replace would corrupt them.  Every
   restored DOI is asserted against `^10\\.\\d{4,9}/`.
2. `NMR_type` is not a clean nucleus label.  It carries decoupling brackets
   (`{1H}31P NMR`) and isotope-less forms (`B NMR`, `P NMR`, `Si NMR`).  The
   isotope-less rows are DROPPED rather than guessed at: "B NMR" is *probably* 11B
   given the paper's stated scope, but 10B also occurs in this file, so guessing
   would silently merge two nuclei.  Brackets are stripped, then a strict
   `^(\\d+)([A-Z][a-z]?)$` parse is required.
3. Molecules are keyed by InChIKey, NOT by the raw SMILES string, because the same
   molecule appears under many non-canonical SMILES spellings across papers;
   keying on SMILES would split one molecule into many nodes.  RDKit sanitisation
   failures are dropped, not coerced.
4. `iterrows()`/positional access is used rather than `itertuples()`: several
   column names here are fine, but the corpus convention exists because
   `itertuples()` mangles dotted names, and this file is read positionally anyway.

Run:
    python -m data_pipeline.harvest_nmrexp
"""
from __future__ import annotations

import ast
import os
import re
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "nmrexp")
PROC = os.path.join(DATA_ROOT, "processed", "nmrexp")
PARQUET = os.path.join(RAW, "NMRexp_10to24_1_1004.parquet")

SOURCE_DOMAIN = "nmrexp"
DOI = "10.5281/zenodo.17296666"

# Per-nucleus spectrum caps (see SUBSAMPLING above). None = keep all.
# (calibrated: this source yields ~17.7 triples per spectrum, so ~105k spectra lands
#  just under the 2M cap. The first run at 45k/45k/15k/8k/8k gave 2,184,401 -> over.)
NUCLEUS_CAP = {"1H": 38000, "13C": 38000, "19F": 13000,
               "31P": 7000, "11B": 7000, "29Si": None}

# gyromagnetic ratios, MHz/T, |gamma|/2pi -- used to convert an observed frequency
# to the 1H-equivalent frequency (i.e. to identify the magnet).
GAMMA = {"1H": 42.577, "13C": 10.7084, "19F": 40.078,
         "31P": 17.235, "11B": 13.663, "29Si": 8.4655}

# Standard NMR chemical-shift regions. (upper_bound_exclusive, bin_id, bin_text)
SHIFT_BINS = {
    "1H": [(0, "shift_1h_neg_0_ppm", "1H upfield/hydride (<0 ppm)"),
           (2, "shift_1h_0_2_ppm", "1H alkyl (0-2 ppm)"),
           (3, "shift_1h_2_3_ppm", "1H allylic/alpha-carbonyl (2-3 ppm)"),
           (4.5, "shift_1h_3_4.5_ppm", "1H alpha-heteroatom (3-4.5 ppm)"),
           (6.5, "shift_1h_4.5_6.5_ppm", "1H olefinic/anomeric (4.5-6.5 ppm)"),
           (8.5, "shift_1h_6.5_8.5_ppm", "1H aromatic (6.5-8.5 ppm)"),
           (10, "shift_1h_8.5_10_ppm", "1H heteroaromatic/aldehyde (8.5-10 ppm)"),
           (None, "shift_1h_10_inf_ppm", "1H carboxylic/H-bonded (>10 ppm)")],
    "13C": [(0, "shift_13c_neg_0_ppm", "13C upfield (<0 ppm)"),
            (40, "shift_13c_0_40_ppm", "13C aliphatic (0-40 ppm)"),
            (70, "shift_13c_40_70_ppm", "13C alpha-heteroatom (40-70 ppm)"),
            (95, "shift_13c_70_95_ppm", "13C oxygenated/alkyne (70-95 ppm)"),
            (125, "shift_13c_95_125_ppm", "13C olefinic/aromatic-upfield (95-125 ppm)"),
            (150, "shift_13c_125_150_ppm", "13C aromatic (125-150 ppm)"),
            (180, "shift_13c_150_180_ppm", "13C carboxyl/ester/amide (150-180 ppm)"),
            (220, "shift_13c_180_220_ppm", "13C ketone/aldehyde (180-220 ppm)"),
            (None, "shift_13c_220_inf_ppm", "13C downfield (>220 ppm)")],
    "19F": [(-200, "shift_19f_neg_inf_-200_ppm", "19F (<-200 ppm)"),
            (-150, "shift_19f_-200_-150_ppm", "19F alkyl-F (-200 to -150 ppm)"),
            (-100, "shift_19f_-150_-100_ppm", "19F (-150 to -100 ppm)"),
            (-70, "shift_19f_-100_-70_ppm", "19F CF3/CF2 (-100 to -70 ppm)"),
            (-50, "shift_19f_-70_-50_ppm", "19F CF3 (-70 to -50 ppm)"),
            (0, "shift_19f_-50_0_ppm", "19F aryl-F (-50 to 0 ppm)"),
            (50, "shift_19f_0_50_ppm", "19F (0 to 50 ppm)"),
            (None, "shift_19f_50_inf_ppm", "19F downfield (>50 ppm)")],
    "31P": [(-50, "shift_31p_neg_inf_-50_ppm", "31P (<-50 ppm)"),
            (-20, "shift_31p_-50_-20_ppm", "31P phosphite/phosphine (-50 to -20 ppm)"),
            (0, "shift_31p_-20_0_ppm", "31P phosphine (-20 to 0 ppm)"),
            (25, "shift_31p_0_25_ppm", "31P phosphonate/phosphate (0 to 25 ppm)"),
            (50, "shift_31p_25_50_ppm", "31P phosphine oxide (25 to 50 ppm)"),
            (100, "shift_31p_50_100_ppm", "31P (50 to 100 ppm)"),
            (None, "shift_31p_100_inf_ppm", "31P downfield (>100 ppm)")],
    "11B": [(-20, "shift_11b_neg_inf_-20_ppm", "11B borate (<-20 ppm)"),
            (0, "shift_11b_-20_0_ppm", "11B tetracoordinate (-20 to 0 ppm)"),
            (10, "shift_11b_0_10_ppm", "11B (0 to 10 ppm)"),
            (25, "shift_11b_10_25_ppm", "11B boronate ester (10 to 25 ppm)"),
            (50, "shift_11b_25_50_ppm", "11B tricoordinate borane (25 to 50 ppm)"),
            (None, "shift_11b_50_inf_ppm", "11B downfield (>50 ppm)")],
    "29Si": [(-100, "shift_29si_neg_inf_-100_ppm", "29Si siliconate (<-100 ppm)"),
             (-50, "shift_29si_-100_-50_ppm", "29Si siloxane (-100 to -50 ppm)"),
             (-20, "shift_29si_-50_-20_ppm", "29Si (-50 to -20 ppm)"),
             (0, "shift_29si_-20_0_ppm", "29Si alkylsilane (-20 to 0 ppm)"),
             (25, "shift_29si_0_25_ppm", "29Si silane (0 to 25 ppm)"),
             (None, "shift_29si_25_inf_ppm", "29Si downfield (>25 ppm)")],
}

FIELD_BINS = [(250, "field_1h_equiv_0_250_mhz", "<250 MHz (1H-equiv.)"),
              (350, "field_1h_equiv_250_350_mhz", "250-350 MHz (1H-equiv.)"),
              (450, "field_1h_equiv_350_450_mhz", "350-450 MHz (1H-equiv.)"),
              (550, "field_1h_equiv_450_550_mhz", "450-550 MHz (1H-equiv.)"),
              (650, "field_1h_equiv_550_650_mhz", "550-650 MHz (1H-equiv.)"),
              (750, "field_1h_equiv_650_750_mhz", "650-750 MHz (1H-equiv.)"),
              (None, "field_1h_equiv_750_inf_mhz", ">750 MHz (1H-equiv.)")]

J_BINS = [(2, "j_coupling_0_2_hz", "0-2 Hz (long-range)"),
          (5, "j_coupling_2_5_hz", "2-5 Hz (meta/allylic)"),
          (8, "j_coupling_5_8_hz", "5-8 Hz (aromatic ortho)"),
          (12, "j_coupling_8_12_hz", "8-12 Hz (vicinal)"),
          (16, "j_coupling_12_16_hz", "12-16 Hz (geminal/cis-vinyl)"),
          (20, "j_coupling_16_20_hz", "16-20 Hz (trans-vinyl)"),
          (None, "j_coupling_20_inf_hz", ">20 Hz")]

SIGNAL_BINS = [(2, "n_signals_1", "1 signal"),
               (4, "n_signals_2_3", "2-3 signals"),
               (7, "n_signals_4_6", "4-6 signals"),
               (11, "n_signals_7_10", "7-10 signals"),
               (21, "n_signals_11_20", "11-20 signals"),
               (None, "n_signals_20_inf", ">20 signals")]

_NUC_RE = re.compile(r"^(\d+)([A-Z][a-z]?)$")
_MULT_RE = re.compile(r"^[a-z]{1,6}$")
_FREQ_RE = re.compile(r"([-+]?\d+(?:\.\d+)?)")
_DOI_RE = re.compile(r"^10\.\d{4,9}/")


def _norm(s) -> str:
    s = re.sub(r"\s+", "_", str(s).strip().lower())
    return re.sub(r"[^a-z0-9_.+\-]", "", s)


def _ladder(value, bins):
    for hi, bid, txt in bins:
        if hi is None or value < hi:
            return bid, txt
    return bins[-1][1], bins[-1][2]


def parse_nucleus(nmr_type: str):
    """'{1H}31P NMR' -> '31P'.  'B NMR' -> None (isotope unknown, never guessed)."""
    s = re.sub(r"\{[^}]*\}", "", str(nmr_type)).replace("NMR", "").strip()
    m = _NUC_RE.match(s)
    if not m:
        return None
    return f"{m.group(1)}{m.group(2)}"


def restore_doi(filename: str) -> str:
    """'10.1021_acs.orglett.3c00718' -> '10.1021/acs.orglett.3c00718'.

    Only the FIRST underscore becomes '/': the DOI prefix is always `10.<digits>`
    and the suffix may itself contain underscores, so a global replace corrupts it.

    TRAP: one filename is `10.1039_d3sc06408e (1)` -- a browser's duplicate-download
    suffix that survived into the dataset.  Left alone it forks one paper into the
    two publication nodes `pub:10.1039/d3sc06408e` and `pub:10.1039/d3sc06408e (1)`,
    which the validator caught as a non-conforming id.  The ` (N)` suffix is stripped
    and any DOI still containing whitespace is rejected outright.

    314 further `Filename` values are not DOIs at all but raw SI filenames
    (`cs9b05608_si_001`, `41929_2019_330_moesm1_esm`).  These fail the `10.<digits>/`
    assertion and correctly yield no publication node and an empty `doi` column,
    rather than an invented one.
    """
    s = str(filename).strip().lower()
    s = re.sub(r"\s*\(\d+\)$", "", s)
    if "_" not in s:
        return ""
    doi = s.replace("_", "/", 1)
    if re.search(r"\s", doi):
        return ""
    return doi if _DOI_RE.match(doi) else ""


def parse_peaks(processed: str, nucleus: str):
    """-> (shifts, multiplicities, j_values).

    Two upstream formats:
      1H     : [('m', [], '2H', 7.27, 7.24), ...]   (mult, [J strings], nH, hi, lo)
      others : [(180.0, 'd', 300.8), ...]           (shift, mult, J)
    """
    shifts, mults, js = [], [], []
    try:
        peaks = ast.literal_eval(processed)
    except Exception:
        return shifts, mults, js
    if not isinstance(peaks, (list, tuple)):
        return shifts, mults, js
    for p in peaks:
        if not isinstance(p, (list, tuple)) or not p:
            continue
        if nucleus == "1H" and isinstance(p[0], str):
            if len(p) < 5:
                continue
            mult, jlist, _nh, hi, lo = p[0], p[1], p[2], p[3], p[4]
            for v in (hi, lo):
                if isinstance(v, (int, float)):
                    shifts.append(float(v))
            if isinstance(mult, str):
                mults.append(mult)
            for j in (jlist or []):
                m = _FREQ_RE.search(str(j))
                if m:
                    js.append(abs(float(m.group(1))))
        else:
            if isinstance(p[0], (int, float)):
                shifts.append(float(p[0]))
            if len(p) > 1 and isinstance(p[1], str):
                mults.append(p[1])
            if len(p) > 2 and isinstance(p[2], (int, float)):
                js.append(abs(float(p[2])))
    return shifts, mults, js


# --------------------------------------------------------------- subsampling --

def select_rows(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["nucleus"] = df["NMR_type"].map(parse_nucleus)
    n_before = len(df)
    dropped = df["nucleus"].isna().sum()
    df = df[df["nucleus"].notna()]
    unknown = ~df["nucleus"].isin(SHIFT_BINS)
    print(f"[nucleus] {dropped} rows had no parseable isotope "
          f"({sorted(set(pd.Series(df['NMR_type']).unique()[:0]))or ''}"
          f"e.g. 'B NMR'/'P NMR'/'Si NMR'; NOT guessed)")
    print(f"[nucleus] {int(unknown.sum())} rows of nuclei outside the 6 with defined "
          f"shift ladders: {sorted(set(df.loc[unknown,'nucleus']))}")
    df = df[~unknown]

    keep = []
    for nuc, grp in df.groupby("nucleus", sort=True):
        idx = grp.index.to_numpy()          # original file order preserved
        cap = NUCLEUS_CAP.get(nuc)
        if cap is None or len(idx) <= cap:
            sel = idx
            how = "all"
        else:
            pos = np.unique(np.linspace(0, len(idx) - 1, cap).round().astype(int))
            sel = idx[pos]
            how = f"linspace {cap}/{len(idx)}"
        keep.append(sel)
        print(f"[sample] {nuc:5} {len(idx):8} -> {len(sel):7}  ({how})")
    out = df.loc[np.sort(np.concatenate(keep))]
    print(f"[sample] {n_before:,} rows -> {len(out):,} spectra kept "
          f"(deterministic, uniform across file order)")
    return out


# -------------------------------------------------------------------- build --

def build_triples(df: pd.DataFrame) -> pd.DataFrame:
    from rdkit import Chem, RDLogger
    from rdkit.Chem import rdMolDescriptors
    from rdkit.Chem.Scaffolds import MurckoScaffold
    RDLogger.DisableLog("rdApp.*")

    rows: list[tuple] = []
    text_of: dict[str, tuple[str, str]] = {}

    def node(nid, text, ntype):
        prev = text_of.get(nid)
        if prev is None:
            text_of[nid] = (text, ntype)
        elif prev != (text, ntype):
            raise AssertionError(f"id {nid!r} used for {prev} and for {(text, ntype)}")
        return nid

    def emit(h, r, rt, t, prov, doi=""):
        rows.append((h, r, t, text_of[h][0], rt, text_of[t][0],
                     text_of[h][1], text_of[t][1], SOURCE_DOMAIN, prov, doi))

    def binnode(bid, txt):
        return node(f"bin:{_norm(bid)}", txt, "Bin")

    def clsnode(key, txt):
        return node(f"class:{_norm(key)}", txt, "Class")

    # ---- molecules: SMILES -> InChIKey, once per distinct SMILES ------------
    smiles = sorted(set(df["SMILES"].astype(str)))
    print(f"[rdkit] canonicalising {len(smiles):,} distinct SMILES ...")
    mol_of: dict[str, tuple[str, str, str, str]] = {}   # smiles -> (ikey, formula, scaffold_ikey, elements)
    n_bad = 0
    ikey_smiles = defaultdict(set)
    for i, smi in enumerate(smiles):
        if i and i % 25000 == 0:
            print(f"   {i:,}/{len(smiles):,}", flush=True)
        m = Chem.MolFromSmiles(smi)
        if m is None:
            n_bad += 1
            continue
        try:
            ikey = Chem.MolToInchiKey(m)
            if not ikey:
                n_bad += 1
                continue
            formula = rdMolDescriptors.CalcMolFormula(m)
            els = tuple(sorted({a.GetSymbol() for a in m.GetAtoms()}))
            try:
                sc = MurckoScaffold.GetScaffoldForMol(m)
                sik = Chem.MolToInchiKey(sc) if sc is not None and sc.GetNumAtoms() else ""
            except Exception:
                sik = ""
        except Exception:
            n_bad += 1
            continue
        mol_of[smi] = (ikey, formula, sik, els)
        ikey_smiles[ikey].add(smi)
    print(f"[rdkit] {len(mol_of):,} usable, {n_bad:,} unparseable SMILES dropped")
    merged = sum(1 for v in ikey_smiles.values() if len(v) > 1)
    print(f"[rdkit] {len(ikey_smiles):,} distinct InChIKeys; {merged:,} of them were "
          f"written as >1 SMILES spelling upstream (correctly merged, not duplicated)")

    # molecule-intrinsic edges, emitted once per molecule
    seen_mol: set[str] = set()

    def ensure_mol(smi):
        rec = mol_of.get(smi)
        if rec is None:
            return None
        ikey, formula, sik, els = rec
        mid = node(f"mol:{_norm(ikey)}", ikey, "Molecule")
        if ikey in seen_mol:
            return mid
        seen_mol.add(ikey)
        prov = f"nmrexp#mol:{ikey}"
        for e in els:
            emit(mid, "contains_element", "contains element",
                 node(f"elem:{_norm(e)}", e, "Element"), prov)
        emit(mid, "has_molecular_formula", "has molecular formula",
             node(f"formula:{_norm(formula)}", formula, "Formula"), prov)
        if sik and sik != ikey:
            emit(mid, "has_murcko_scaffold", "has murcko scaffold",
                 node(f"scaf:{_norm(sik)}", sik, "Scaffold"), prov)
        return mid

    # ---- spectra -----------------------------------------------------------
    n_spec = 0
    mult_vocab = Counter()
    cols = ["SMILES", "nucleus", "NMR_solvent", "NMR_frequency", "NMR_processed",
            "Filename", "Atom_number_diff_env"]
    sub = df[cols]
    for ridx, r in sub.iterrows():
        mid = ensure_mol(str(r["SMILES"]))
        if mid is None:
            continue
        nuc = r["nucleus"]
        prov = f"nmrexp#{ridx}"
        doi = restore_doi(r["Filename"])
        ev = node(f"meas:nmrexp_{ridx}", f"NMRexp {nuc} spectrum {ridx}", "NmrSpectrum")
        emit(mid, "has_nmr_spectrum", "has nmr spectrum", ev, prov, doi)
        emit(ev, "measured_nucleus", "measured nucleus",
             clsnode(f"nucleus_{nuc}", nuc), prov, doi)

        solv = str(r["NMR_solvent"]).strip()
        if solv and solv not in ("not_known", "mixed"):
            emit(ev, "measured_in_solvent", "measured in solvent",
                 node(f"solvent:{_norm(solv)}", solv, "Solvent"), prov, doi)

        m = _FREQ_RE.search(str(r["NMR_frequency"]))
        if m:
            f_obs = float(m.group(1))
            if f_obs > 0:
                f_1h = f_obs * GAMMA["1H"] / GAMMA[nuc]
                bid, btxt = _ladder(f_1h, FIELD_BINS)
                emit(ev, "at_spectrometer_field", "at spectrometer field",
                     binnode(bid, btxt), prov, doi)

        shifts, mults, js = parse_peaks(str(r["NMR_processed"]), nuc)
        for s in {(_ladder(v, SHIFT_BINS[nuc])) for v in shifts}:
            emit(ev, "has_shift_in_region", "has shift in region",
                 binnode(s[0], s[1]), prov, doi)
        for mu in {x.strip().lower() for x in mults}:
            if _MULT_RE.match(mu):
                mult_vocab[mu] += 1
                emit(ev, "has_multiplicity", "has multiplicity",
                     clsnode(f"multiplicity_{mu}", mu), prov, doi)
        for j in {(_ladder(v, J_BINS)) for v in js if 0 < v < 1000}:
            emit(ev, "has_j_coupling", "has j coupling", binnode(j[0], j[1]), prov, doi)

        if shifts:
            bid, btxt = _ladder(len(shifts), SIGNAL_BINS)
            emit(ev, "has_signal_count", "has signal count", binnode(bid, btxt), prov, doi)

        nenv = r["Atom_number_diff_env"]
        if pd.notna(nenv) and int(nenv) > 0:
            bid, btxt = _ladder(int(nenv), SIGNAL_BINS)
            emit(ev, "has_distinct_environment_count", "has distinct environment count",
                 binnode(bid.replace("n_signals", "n_environments"),
                         btxt.replace("signal", "environment")), prov, doi)

        if doi:
            emit(ev, "reported_in", "reported in",
                 node(f"pub:{doi}", doi, "Publication"), prov, doi)
        n_spec += 1

    print(f"[build] {n_spec:,} spectra emitted; multiplicity vocabulary = "
          f"{len(mult_vocab)} ({', '.join(k for k, _ in mult_vocab.most_common(12))})")

    df_out = pd.DataFrame(rows, columns=COLUMNS + ["doi"])
    df_out = df_out.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    df_out = df_out[df_out.head_id != df_out.tail_id].reset_index(drop=True)
    return df_out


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


def harvest_nmrexp() -> dict:
    if not os.path.exists(PARQUET):
        raise SystemExit(f"missing {PARQUET} — see this file's docstring for the curl command")
    print("[load] reading parquet ...")
    df = pd.read_parquet(PARQUET, columns=[
        "Filename", "SMILES", "NMR_type", "NMR_frequency", "NMR_solvent",
        "NMR_processed", "Atom_number_diff_env"])
    print(f"[load] {len(df):,} rows")
    sel = select_rows(df)
    del df
    out = build_triples(sel)
    assert_ids_injective(out)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(out, PROC)
    print(f"[nmrexp] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in out["relation_id"].value_counts().items():
        print(f"    {rel:34} {n}")
    return stats


if __name__ == "__main__":
    harvest_nmrexp()
