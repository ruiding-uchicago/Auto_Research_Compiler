"""Phase 0 harvest -- ExoMol molecular line-list metadata KG (id="exomol").

################################################################################
#  *** SHARE-ALIKE (CC BY-SA 4.0) -- THIS KG IS VIRAL. READ BEFORE SHIPPING. ***
#
#  Verbatim from https://www.exomol.com/data/licence/ :
#
#      "All data in ExoMol is released under the Creative Commons
#       Attribution-ShareAlike 4.0 International (CC BY-SA 4.0) licence."
#
#  ShareAlike is INFECTIOUS: "If you remix, transform, or build upon the
#  material, you must distribute your contributions under the same license as
#  the original."  This KG is a derivative work of ExoMol metadata, so it
#  inherits CC BY-SA 4.0.  Per harvest conventions section 6 it MUST ship as a
#  SEPARATE LAYER and must NOT be silently merged into a permissive
#  (CC0 / CC-BY / MIT) release of the corpus.  Attribution to ExoMol and a
#  link to the licence are required downstream.
################################################################################

Source
------
The ExoMol database (Tennyson, Yurchenko et al., UCL), the reference collection
of high-temperature molecular line lists used to model exoplanet and cool-star
atmospheres.

    master index : https://www.exomol.com/db/exomol.all      (v20260605)
    per dataset  : https://www.exomol.com/db/<Formula>/<iso-slug>/<dataset>/
                   <iso-slug>__<dataset>.def
    primary ref  : doi:10.1016/j.jqsrt.2024.109083

The master index declares 102 molecules / 242 isotopologues / 250 datasets, and
this parser reproduces all three counts exactly (see the assertions in
`parse_master`).

SCOPE -- METADATA + BINNED STATISTICS ONLY  (deliberate, per the harvest conventions sec 6)
-------------------------------------------------------------------------------
ExoMol's actual payload is the `.states` / `.trans` files: tens of billions of
individual rovibronic transitions (one dataset alone, 32S-16O3 UYT2, holds
21,413,927,818 transitions).  Importing lines would dwarf the entire 39.7M-triple
corpus by three orders of magnitude and would be a pure time-series dump, not a
relational structure.  We therefore harvest ONLY the catalogue layer:

  * the molecule -> isotopologue -> line-list-dataset hierarchy,
  * per-isotopologue physical identity (isotopic composition, mass, point group,
    irreducible representations, InChI key, CAS number),
  * per-dataset SUMMARY STATISTICS of the line list (number of transitions,
    number of states, temperature ceiling, wavenumber ceiling, ...) reduced to
    physically meaningful BINS,
  * per-dataset capability flags (which derived data products exist) and the
    quantum-number schema the dataset uses.

No `.states`/`.trans` file is downloaded or parsed.  The 250 `.def` files are
cached under data/raw/exomol/def/ so the build is reproducible offline.

KG model
--------
The line-list DATASET is a first-class node, which is what makes this
relational rather than a flat attribute table: one isotopologue may carry
several competing line lists (8 isotopologues do -- e.g. 1H2, 12C-16O,
14N-1H -- which is why 250 datasets sit under only 242 isotopologues), and the
statistics attach to the dataset, not to the molecule.

    mol:alcl        --has_isotopologue-->              iso:27al-35cl
    mol:alcl        --has_molecule_name-->             class:aluminium_monochloride
    mol:alcl        --contains_element-->              elem:al
    iso:27al-35cl   --has_linelist-->                  ds:27al-35cl__ynat
    iso:27al-35cl   --contains_element-->              elem:cl
    iso:27al-35cl   --contains_isotope-->              class:27al
    iso:27al-35cl   --has_inchikey-->                  key:izmhkhhrlnwlmk-mhgbrshdsa-m
    iso:27al-35cl   --has_mass_bin-->                  bin:mass_30_60_da
    iso:27al-35cl   --has_symmetry_group-->            class:c
    ds:...__ynat    --has_line_count_bin-->            bin:n_transitions_1e5_1e6
    ds:...__ynat    --has_max_temperature_bin-->       bin:tmax_3000_5000_k
    ds:...__ynat    --provides_data_product-->         class:lifetimes
    ds:...__ynat    --defines_quantum_label-->         class:elecstate

NEW ID PREFIXES (declared per the harvest conventions sec 2, which permits new prefixes if
they are stated):
    iso:   an isotopologue (e.g. `iso:27al-35cl`) -- a specific isotopic variant
           of a molecule.  Distinct from `mol:` because the physics (mass,
           nuclear spin degeneracy, line positions) is isotope-specific.
    ds:    a published line-list dataset (e.g. `ds:1h2-16o__pokazatel`).  This
           is the reified "measurement/compilation event" of this KG.
    key:   an InChI key (`key:izmhkhhrlnwlmk-mhgbrshdsa-m`).
    cas:   a CAS registry number (`cas:7446-11-9`).
NOTE on cross-KG joining: the corpus keys molecules by lowercased *standard*
InChI key under `mol:` (somas, reddb, nmrshiftdb).  ExoMol's keys are
ISOTOPE-SPECIFIC (…-MHGBRSHDSA-M), so they do NOT equal those standard keys and
are deliberately NOT emitted as `mol:` nodes -- doing so would forge false
identities.  The connectivity-skeleton (first 14 chars) IS shared across
isotopologues and is emitted separately as `has_inchikey_skeleton`, which is the
honest join surface.

Binning -- physically meaningful, not quantiles (the harvest conventions sec 3)
--------------------------------------------------------------------
    mass              0-2 / 2-10 / 10-30 / 30-60 / 60-100 / 100-200 / 200+ Da
                      (H2 ; light hydrides ; diatomic 2nd row ; ... )
    atom count        2 / 3 / 4 / 5 / 6-10 / 11+  (diatomic, triatomic, ...)
    Tmax              0-500 / 500-1000 / 1000-2000 / 2000-3000 / 3000-5000 /
                      5000-10000 / 10000+ K  (planetary -> brown dwarf -> stellar)
    n_transitions     decades 1e3 .. 1e12
    n_states          decades 1e2 .. 1e9
    max wavenumber    spectroscopic bands: 0-100 (THz/far-IR) / 100-1000 (far-IR)
                      / 1000-4000 (mid-IR) / 4000-14000 (near-IR) /
                      14000-25000 (visible) / 25000-50000 (UV) / 50000+ (VUV) cm-1
    Lorentzian HWHM   0-0.02 / 0.02-0.05 / 0.05-0.1 / 0.1-0.2 / 0.2+ cm-1/bar
    T exponent        0-0.25 / 0.25-0.5 / 0.5-0.75 / 0.75-1.0 / 1.0+

year / doi
----------
`year` is taken from the dataset VERSION stamp (YYYYMMDD), which is a genuine
recorded release date -- only the first four characters are used, because two
stamps carry impossible months (20192207, 20221307) and would break date
parsing.  Rows derived from the master index alone (molecule-level facts) carry
a null year.  NOTHING is fabricated.
`doi` is always "" : the `.def` files carry no DOI field (the six files that
grep as "doi" are InChI keys containing the literal substring ZDOI).

Run:
    python -m data_pipeline.harvest_exomol
"""
from __future__ import annotations

import math
import os
import re
import time
import urllib.error
import urllib.request

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "exomol")
PROC = os.path.join(DATA_ROOT, "processed", "exomol")

MASTER = os.path.join(RAW, "exomol.all")
DEF_DIR = os.path.join(RAW, "def")
MASTER_URL = "https://www.exomol.com/db/exomol.all"
UA = "research data pipeline"

SOURCE_DOMAIN = "exomol"

# ---------------------------------------------------------------------------
# bin edges (physically meaningful; see module docstring)
# ---------------------------------------------------------------------------
_MASS_EDGES = [0, 2, 10, 30, 60, 100, 200, math.inf]
_NATOM_EDGES = [2, 3, 4, 5, 6, 11, math.inf]
_TMAX_EDGES = [0, 500, 1000, 2000, 3000, 5000, 10000, math.inf]
_NTRANS_EDGES = [0, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9, 1e10, 1e11, 1e12, math.inf]
_NSTATE_EDGES = [0, 1e2, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9, math.inf]
_WNO_EDGES = [0, 100, 1000, 4000, 14000, 25000, 50000, math.inf]
_HWHM_EDGES = [0, 0.02, 0.05, 0.1, 0.2, math.inf]
_TEXP_EDGES = [0, 0.25, 0.5, 0.75, 1.0, math.inf]


def _num_slug(x: float) -> str:
    if x == math.inf:
        return "inf"
    if float(x).is_integer() and abs(x) < 1e15:
        return str(int(x))
    return f"{x:g}".replace(".", "p").replace("-", "neg").replace("+", "")


def _num_txt(x: float) -> str:
    if x == math.inf:
        return "inf"
    if float(x) >= 1e3 and float(x).is_integer():
        # keep decades readable: 1e+06 -> 1e6
        s = f"{x:g}"
        return s.replace("e+0", "e").replace("e+", "e")
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


def _bin(prop: str, v, edges: list[float], unit: str = "", unit_txt: str = ""):
    """Map a value onto its half-open bin -> (bin_id, bin_text) or None."""
    if v is None or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= v < hi:
            bid = f"bin:{prop}_{_num_slug(lo)}_{_num_slug(hi)}"
            if unit:
                bid += f"_{unit}"
            txt = f"{_num_txt(lo)}-{_num_txt(hi)}"
            if unit_txt:
                txt += f" {unit_txt}"
            return bid, txt
    return None


# ---------------------------------------------------------------------------
# Symbol-aware, collision-checked slugging.
#
# A naive `[^a-z0-9]+ -> _` slug MERGES PHYSICALLY DISTINCT LABELS in this
# source, which is exactly the failure mode that cost the first harvest wave 226
# molecules and 239 species.  Concretely, in ExoMol:
#     Sigma+ / Sigma-        -> both "sigma"       (distinct symmetry species!)
#     A' / A"  , E' / E"     -> both "a" / "e"     (distinct irreps!)
#     +/-                    -> ""                 (empty id -> invalid)
#     Herzberg:L2 / :l2      -> both "herzberg_l2" (upper/lower L are different
#                                                   quantum numbers)
# so the symbols carry meaning and must be transliterated, not deleted.
# ---------------------------------------------------------------------------
_SYMBOLS = [("+", " plus "), ("-", " minus "), ("'", " prime "),
            ('"', " dprime "), ("*", " star ")]


def _base_slug(t: str, maxlen: int = 80) -> str:
    """Slug for FREE-TEXT physics labels: +/-/'/" carry meaning, so spell them."""
    s = str(t).strip()
    for sym, word in _SYMBOLS:
        s = s.replace(sym, word)
    s = re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    return s[:maxlen].strip("_")


def _ident_slug(t: str, maxlen: int = 80) -> str:
    """Slug for STRUCTURAL identifiers (formula, iso-slug, dataset key).

    Here `-` is ExoMol's atom SEPARATOR (`27Al-35Cl`), not a minus sign, and `.`
    can appear in formulae, so both are preserved -- house style already ships
    ids like `mat:ba0.2la1.8cu1o4-y`.  A trailing `+` marks a cation and is
    rendered `_p`, which is ExoMol's own convention in its URL paths (CH+ is
    served under /db/CH_p/).  Running `_base_slug` here would emit the
    unreadable and semantically wrong `12c_minus_16o`.
    """
    s = str(t).strip().replace("+", "_p")
    s = re.sub(r"[^a-z0-9.\-_]+", "_", s.lower()).strip("_")
    return s[:maxlen].strip("_-")


class VocabSlugger:
    """Injective slugger over a CLOSED vocabulary.

    Two opposite failure modes have to be handled at once:

      * SPURIOUS SPLIT -- the source spells one thing two ways.  `TROVE: Coef`
        and `TROVE:Coef` are the same quantum label with a stray space, and
        `C3V` / `C3v` are the same point group.  These must MERGE onto one node.
        Whitespace around punctuation is therefore canonicalised away, and
        vocabularies whose casing is conventional rather than meaningful are
        declared `case_sensitive=False`.
      * SPURIOUS MERGE -- the naive slug destroys a real distinction.
        `Sigma+`/`Sigma-` and `Herzberg:L2`/`Herzberg:l2` are different physics.
        Symbols are transliterated (see `_base_slug`), and anything that still
        collides gets a deterministic `_v2`, `_v3`, ... suffix rather than being
        silently unified.

    Vocabularies are accumulated with `observe` and frozen with `finalize`;
    the display form chosen for a merged key is the most frequent spelling in
    the source (ties broken lexicographically), so the output is deterministic.
    """

    def __init__(self, name: str, case_sensitive: bool = True,
                 identifier: bool = False):
        self.name = name
        self.case_sensitive = case_sensitive
        self.identifier = identifier
        self._seen: dict[str, dict[str, int]] = {}
        self._slug: dict[str, str] = {}
        self._display: dict[str, str] = {}
        self.disambiguated: list[tuple[str, str]] = []
        self._final = False

    @staticmethod
    def canon(value: str) -> str:
        """Collapse whitespace, incl. whitespace hugging punctuation."""
        v = re.sub(r"\s+", " ", str(value).strip())
        return re.sub(r"\s*([^\w\s])\s*", r"\1", v)

    def key(self, value: str) -> str:
        c = self.canon(value)
        return c if self.case_sensitive else c.lower()

    def observe(self, values) -> None:
        assert not self._final, f"{self.name}: observe() after finalize()"
        for v in values:
            if v is None or str(v).strip() == "":
                continue
            self._seen.setdefault(self.key(v), {}).setdefault(self.canon(v), 0)
            self._seen[self.key(v)][self.canon(v)] += 1

    def finalize(self) -> None:
        used: dict[str, str] = {}
        for k in sorted(self._seen):
            forms = self._seen[k]
            # most frequent spelling wins; lexicographic tie-break = deterministic
            self._display[k] = sorted(forms.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            slugger = _ident_slug if self.identifier else _base_slug
            base = slugger(self._display[k]) or "unnamed"
            slug, n = base, 1
            while slug in used:
                n += 1
                slug = f"{base}_v{n}"
            if n > 1:
                self.disambiguated.append((self._display[k], slug))
            self._slug[k] = slug
            used[slug] = k
        self._final = True
        n_keys, n_ids = len(self._slug), len(set(self._slug.values()))
        assert n_keys == n_ids, (
            f"[exomol] {self.name}: id map is NOT injective -- "
            f"{n_keys} distinct source values collapsed to {n_ids} ids")

    def slug(self, value: str) -> str:
        return self._slug[self.key(value)]

    def text(self, value: str) -> str:
        """Canonical display form for a value (may differ from the raw spelling)."""
        return self._display[self.key(value)]


# ---------------------------------------------------------------------------
# fixed-format `value   # comment` readers
# ---------------------------------------------------------------------------
def _read_records(path: str) -> list[tuple[str, str]]:
    """Return [(value, comment_label), ...] for an ExoMol fixed-format file."""
    out = []
    with open(path, "r", errors="replace") as fh:
        for ln in fh:
            ln = ln.rstrip("\n")
            if not ln.strip():
                continue
            i = ln.find("#")
            if i < 0:
                out.append((ln.strip(), ""))
            else:
                out.append((ln[:i].strip(), ln[i + 1:].strip()))
    return out


def parse_master(path: str) -> list[dict]:
    """Parse exomol.all into [{names, formula, isos:[{...}]}].

    Driven ENTIRELY by the comment labels, never by line offsets or by the
    declared per-molecule isotopologue count: five molecules (CO, CO2, H2, NH,
    SO) declare fewer isotopologues than they actually list, so trusting
    "Number of isotopologues considered" desynchronises the reader.
    """
    mols: list[dict] = []
    hdr: dict[str, str] = {}
    cur = iso = None
    for v, c in _read_records(path):
        if c in ("ID", "Number of molecules in the database",
                 "Number of isotopologues in the database",
                 "Number of datasets in the database"):
            hdr[c] = v
        elif c == "Number of molecule names listed":
            cur = dict(names=[], formula=None, isos=[])
            mols.append(cur)
            iso = None
        elif c == "Name of the molecule":
            cur["names"].append(v)
        elif c == "Molecule chemical formula":
            cur["formula"] = v
        elif c == "Inchi key of isotopologue":
            iso = dict(inchikey=v)
            cur["isos"].append(iso)
        elif c == "Iso-slug":
            iso["slug"] = v
        elif c == "IsoFormula":
            iso["isoformula"] = v
        elif c == "Isotopologue dataset name":
            iso["dataset"] = v
        elif c == "Version number with format YYYYMMDD" and iso is not None:
            iso["version"] = v

    blocks = [(m, i) for m in mols for i in m["isos"]]
    # The file states its own inventory; reproducing it exactly is the proof
    # that the sequential reader never desynchronised.
    assert len(mols) == int(hdr["Number of molecules in the database"]), \
        f"molecule count {len(mols)} != declared {hdr['Number of molecules in the database']}"
    assert len({i["slug"] for _, i in blocks}) == int(
        hdr["Number of isotopologues in the database"]), "isotopologue count mismatch"
    assert len(blocks) == int(hdr["Number of datasets in the database"]), \
        f"dataset count {len(blocks)} != declared"
    assert all(all(k in i for k in ("slug", "isoformula", "dataset", "version"))
               for _, i in blocks), "an isotopologue block is missing a field"
    return mols


def _def_fields(path: str) -> dict:
    """Parse a `.def` file into a dict, keyed by comment label.

    Labels that repeat with a trailing index ("Element symbol 1/2/3") are
    collected into lists under the un-numbered label; the `.def` blocks vary in
    length between datasets, so everything is looked up BY LABEL.
    """
    d: dict[str, list[str]] = {}
    for v, c in _read_records(path):
        if not c:
            continue
        c = re.sub(r"\s+\d+$", "", c).strip()
        d.setdefault(c, []).append(v)
    return d


def _one(d: dict, label: str):
    v = d.get(label)
    return v[0] if v else None


def _f(d: dict, label: str):
    """First float under `label`, or None ('None' appears literally in .def)."""
    v = _one(d, label)
    if v is None:
        return None
    try:
        return float(str(v).split()[0])
    except (ValueError, IndexError):
        return None


def _i(d: dict, label: str):
    v = _f(d, label)
    return None if v is None else int(v)


def fetch_defs(mols: list[dict], sleep: float = 0.2) -> tuple[int, int, list[str]]:
    """Download every dataset's .def into DEF_DIR (cached). -> (fetched, cached, missing)."""
    os.makedirs(DEF_DIR, exist_ok=True)
    fetched = cached = 0
    missing: list[str] = []
    for m, i in [(m, i) for m in mols for i in m["isos"]]:
        fn = f"{i['slug']}__{i['dataset']}.def"
        dest = os.path.join(DEF_DIR, fn)
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            cached += 1
            continue
        # Charged species are served under a `_p` path segment: CH+ -> CH_p.
        url = (f"https://www.exomol.com/db/{m['formula'].replace('+', '_p')}"
               f"/{i['slug']}/{i['dataset']}/{fn}")
        body = None
        for _ in range(2):
            try:
                rq = urllib.request.Request(url, headers={"User-Agent": UA})
                body = urllib.request.urlopen(rq, timeout=60).read()
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    break
                time.sleep(1.0)
            except Exception:
                time.sleep(1.0)
        if body:
            with open(dest, "wb") as fh:
                fh.write(body)
            fetched += 1
        else:
            missing.append(url)
        time.sleep(sleep)
    return fetched, cached, missing


def harvest_exomol(fetch: bool = True) -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(MASTER):
        raise FileNotFoundError(
            f"master index missing. Download it once with:\n"
            f'  curl -sL -A "{UA}" -o {MASTER} "{MASTER_URL}"')

    mols = parse_master(MASTER)
    if fetch:
        got, cach, missing = fetch_defs(mols)
        print(f"[exomol] .def fetched={got} cached={cach} missing={len(missing)}")
        for u in missing:
            print("   MISSING " + u)

    # ---- closed vocabularies, slugged injectively BEFORE any triple is built --
    blocks = [(m, i) for m in mols for i in m["isos"]]
    defs: dict[tuple[str, str], dict] = {}
    for m, i in blocks:
        p = os.path.join(DEF_DIR, f"{i['slug']}__{i['dataset']}.def")
        if os.path.exists(p):
            defs[(i["slug"], i["dataset"])] = _def_fields(p)

    # Point-group casing is a typographic convention, not a distinction: the
    # source writes both "C3V" and "C3v" for the same group, so that vocabulary
    # alone is folded case-insensitively.  Quantum labels are NOT -- Herzberg's
    # upper-case L and lower-case l are different quantum numbers.
    _IDENT = ("molecule", "isotopologue", "dataset")
    vocab = {k: VocabSlugger(k, case_sensitive=(k != "symmetry"),
                             identifier=(k in _IDENT)) for k in
             ("molecule", "isotopologue", "dataset", "name", "element",
              "isotope", "symmetry", "irrep", "quantum_case", "quantum_label",
              "aux_field", "broadener")}
    vocab["molecule"].observe(m["formula"] for m in mols)
    vocab["isotopologue"].observe(i["slug"] for _, i in blocks)
    vocab["dataset"].observe(f"{i['slug']}__{i['dataset']}" for _, i in blocks)
    vocab["name"].observe(n for m in mols for n in m["names"])
    for d in defs.values():
        vocab["element"].observe(d.get("Element symbol", []))
        vocab["symmetry"].observe([_one(d, "Symmetry group")])
        vocab["irrep"].observe(d.get("Irreducible representation label", []))
        vocab["quantum_case"].observe([_one(d, "Quantum case label")])
        vocab["quantum_label"].observe(d.get("Quantum label", []))
        vocab["aux_field"].observe(d.get("Auxiliary title", []))
        vocab["broadener"].observe(d.get("Label for a particular broadener", []))
        iso_n, el_s = d.get("Isotope number", []), d.get("Element symbol", [])
        vocab["isotope"].observe(f"{n}{s}" for n, s in zip(iso_n, el_s))
    for v in vocab.values():
        v.finalize()

    # ---- emit -------------------------------------------------------------
    rows: list[dict] = []
    ent: dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov, year=None):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=h_txt, relation_text=rtxt, tail_text=t_txt,
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov,
            year=year, doi=""))

    def V(kind, value):          # id slug
        return vocab[kind].slug(value)

    def T(kind, value):          # canonical display text for that node
        return vocab[kind].text(value)

    n_ds_with_def = 0
    for m in mols:
        formula = m["formula"]
        m_id = f"mol:{V('molecule', formula)}"
        mprov = "exomol#exomol.all"

        for nm in dict.fromkeys(m["names"]):          # keep order, drop repeats
            emit(m_id, formula, "Molecule", "has_molecule_name", "has molecule name",
                 f"class:{V('name', nm)}", T('name', nm), "Class", mprov)

        # molecule-level element composition = union over its isotopologues
        mol_elems: set[str] = set()

        for i in m["isos"]:
            slug, dsname = i["slug"], i["dataset"]
            iso_id = f"iso:{V('isotopologue', slug)}"
            iso_txt = i["isoformula"]
            ds_key = f"{slug}__{dsname}"
            ds_id = f"ds:{V('dataset', ds_key)}"
            ds_txt = f"{i['isoformula']} {dsname} line list"
            prov = f"exomol#{ds_key}.def"
            # version stamp YYYYMMDD -- two stamps carry an impossible month
            # (20192207, 20221307), so only the year is trusted.
            yr = None
            try:
                y = int(str(i["version"])[:4])
                yr = y if 1990 <= y <= 2035 else None
            except (ValueError, TypeError):
                yr = None

            emit(m_id, formula, "Molecule", "has_isotopologue", "has isotopologue",
                 iso_id, iso_txt, "Isotopologue", mprov)
            emit(iso_id, iso_txt, "Isotopologue", "has_linelist", "has linelist",
                 ds_id, ds_txt, "Dataset", prov, yr)
            emit(iso_id, iso_txt, "Isotopologue", "has_inchikey", "has inchikey",
                 f"key:{i['inchikey'].lower()}", i["inchikey"], "InchiKey", mprov)
            skel = i["inchikey"].split("-")[0]
            emit(iso_id, iso_txt, "Isotopologue",
                 "has_inchikey_skeleton", "has inchikey skeleton",
                 f"key:{skel.lower()}", skel, "InchiKeySkeleton", mprov)

            d = defs.get((slug, dsname))
            if d is None:
                continue
            n_ds_with_def += 1

            # ---- isotopologue identity ------------------------------------
            iso_nums, el_syms = d.get("Isotope number", []), d.get("Element symbol", [])
            for n_, s_ in zip(iso_nums, el_syms):
                lbl = f"{n_}{s_}"
                emit(iso_id, iso_txt, "Isotopologue",
                     "contains_isotope", "contains isotope",
                     f"class:{V('isotope', lbl)}", T('isotope', lbl), "Class", prov)
            for s_ in dict.fromkeys(el_syms):
                mol_elems.add(s_)
                emit(iso_id, iso_txt, "Isotopologue",
                     "contains_element", "contains element",
                     f"elem:{V('element', s_)}", T('element', s_), "Element", prov)

            cas = _one(d, "CAS Registry Number")
            if cas and cas.lower() not in ("none", "n/a", ""):
                emit(iso_id, iso_txt, "Isotopologue", "has_cas_number", "has cas number",
                     f"cas:{cas.strip().lower()}", cas.strip(), "CasNumber", prov)

            sym = _one(d, "Symmetry group")
            if sym:
                emit(iso_id, iso_txt, "Isotopologue",
                     "has_symmetry_group", "has symmetry group",
                     f"class:{V('symmetry', sym)}", T('symmetry', sym), "Class", prov)
            for irr in dict.fromkeys(d.get("Irreducible representation label", [])):
                emit(iso_id, iso_txt, "Isotopologue",
                     "has_irreducible_representation", "has irreducible representation",
                     f"class:{V('irrep', irr)}", T('irrep', irr), "Class", prov)

            for prop, val, edges, unit, utxt, rel in (
                ("mass", _f(d, "Isotopologue mass (Da) and (kg)"), _MASS_EDGES,
                 "da", "Da", "has_mass_bin"),
                ("n_atoms", _i(d, "Number of atoms"), _NATOM_EDGES,
                 "", "atoms", "has_atom_count_bin"),
            ):
                b = _bin(prop, val, edges, unit, utxt)
                if b:
                    emit(iso_id, iso_txt, "Isotopologue", rel, rel.replace("_", " "),
                         b[0], b[1], "Bin", prov)

            # ---- line-list dataset statistics -----------------------------
            for prop, val, edges, unit, utxt, rel in (
                ("n_transitions", _i(d, "Total number of transitions"), _NTRANS_EDGES,
                 "", "transitions", "has_line_count_bin"),
                ("n_states", _i(d, "No. of states in .states file"), _NSTATE_EDGES,
                 "", "states", "has_state_count_bin"),
                ("tmax", _f(d, "Maximum temperature of linelist"), _TMAX_EDGES,
                 "k", "K", "has_max_temperature_bin"),
                ("nu_max", _f(d, "Maximum wavenumber (in cm-1)"), _WNO_EDGES,
                 "cm-1", "cm-1", "has_max_wavenumber_bin"),
                ("complete_energy", _f(d, "Higher energy with complete set of transitions (in cm-1)"),
                 _WNO_EDGES, "cm-1", "cm-1", "has_complete_energy_bin"),
                ("pf_tmax", _f(d, "Maximum temperature of partition function"), _TMAX_EDGES,
                 "k", "K", "has_partition_tmax_bin"),
                ("lorentzian_hwhm",
                 _f(d, "Default value of Lorentzian half-width for all lines (in cm-1/bar)"),
                 _HWHM_EDGES, "cm-1_bar", "cm-1/bar", "has_lorentzian_hwhm_bin"),
                ("temperature_exponent",
                 _f(d, "Default value of temperature exponent for all lines"), _TEXP_EDGES,
                 "", "", "has_temperature_exponent_bin"),
            ):
                b = _bin(prop, val, edges, unit, utxt)
                if b:
                    emit(ds_id, ds_txt, "Dataset", rel, rel.replace("_", " "),
                         b[0], b[1], "Bin", prov, yr)

            qcase = _one(d, "Quantum case label")
            if qcase:
                emit(ds_id, ds_txt, "Dataset", "has_quantum_case", "has quantum case",
                     f"class:{V('quantum_case', qcase)}", T('quantum_case', qcase), "Class", prov, yr)
            for ql in dict.fromkeys(d.get("Quantum label", [])):
                emit(ds_id, ds_txt, "Dataset",
                     "defines_quantum_label", "defines quantum label",
                     f"class:{V('quantum_label', ql)}", T('quantum_label', ql), "Class", prov, yr)
            for aux in dict.fromkeys(d.get("Auxiliary title", [])):
                emit(ds_id, ds_txt, "Dataset",
                     "provides_auxiliary_field", "provides auxiliary field",
                     f"class:{V('aux_field', aux)}", T('aux_field', aux), "Class", prov, yr)
            for br in dict.fromkeys(d.get("Label for a particular broadener", [])):
                emit(ds_id, ds_txt, "Dataset",
                     "has_pressure_broadener", "has pressure broadener",
                     f"class:broadener_{V('broadener', br)}", f"{T('broadener', br)} broadening",
                     "Class", prov, yr)

            # capability flags -> which derived data products the dataset ships
            for label, product, ptxt in (
                ("Cooling function availability (1=yes, 0=no)",
                 "cooling_function", "cooling function"),
                ("Specific heat availability (1=yes, 0=no)",
                 "specific_heat", "specific heat"),
                ("Photo-absorption continuum cross-sections availability (1=yes, 0=no)",
                 "continuum_cross_sections", "continuum cross sections"),
                ("Uncertainty availability (1=yes, 0=no)",
                 "uncertainties", "uncertainties"),
                ("Lifetime availability (1=yes, 0=no)", "lifetimes", "lifetimes"),
                ("Lande g-factor availability (1=yes, 0=no)",
                 "lande_g_factors", "Lande g-factors"),
                ("Hyperfine resolved dataset (1=yes, 0=no)",
                 "hyperfine_resolution", "hyperfine resolution"),
            ):
                if _i(d, label) == 1:
                    emit(ds_id, ds_txt, "Dataset",
                         "provides_data_product", "provides data product",
                         f"class:{product}", ptxt, "Class", prov, yr)

        for s_ in sorted(mol_elems):
            emit(m_id, formula, "Molecule", "contains_element", "contains element",
                 f"elem:{V('element', s_)}", T('element', s_), "Element", mprov)

    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain",
        "provenance", "year", "doi"])
    df["year"] = df["year"].astype("Int64")
    df = df.drop_duplicates()
    assert len(df) > 0, "no triples built"
    assert (df.head_id != df.tail_id).all(), "self-loop emitted"

    # Final gate: every id must still be traceable to exactly one source value.
    n_mol = df.loc[df.head_id.str.startswith("mol:"), "head_id"].nunique()
    n_iso = len({e for e in ent if e.startswith("iso:")})
    n_ds = len({e for e in ent if e.startswith("ds:")})
    assert n_mol == len(mols), f"molecule ids collapsed: {n_mol} != {len(mols)}"
    assert n_iso == len({i['slug'] for _, i in blocks}), "isotopologue ids collapsed"
    assert n_ds == len(blocks), f"dataset ids collapsed: {n_ds} != {len(blocks)}"

    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()),
                 columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[exomol] molecules={len(mols)} isotopologues={n_iso} datasets={n_ds} "
          f"(.def parsed for {n_ds_with_def})")
    print(f"  triples={len(df)} entities={len(ent)} relations={len(rels)}")
    for name, v in vocab.items():
        if v.disambiguated:
            print(f"  [collision] {name}: {v.disambiguated}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_exomol()
