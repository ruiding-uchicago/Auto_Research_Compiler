"""Shared helpers for the Materials Data Facility / Foundry harvest batch.

Every KG in this batch comes from ONE MDF dataset = one DOI + one paper + one
generation campaign.  MDF itself is a *repository*, not a KG; nothing here is
allowed to split one dataset across several KGs, or to merge several datasets
into one.  See the per-script docstrings for the campaign identity evidence.

All raw payloads are fetched anonymously over HTTPS from the MDF Petrel
collection:

    https://data.materialsdatafacility.org/{mdf_open|foundry}/<source_id>/<path>

(The MDF HTTPS server serves individual files without credentials but
refuses directory listings, so every harvest script hard-codes the exact file
path taken from the dataset's MDF Search metadata.)

Design rules enforced here (the harvest conventions secs. 2-4):
  * ids are `<prefix>:<normalized_text>`; `KG.entity()` REFUSES to let two
    different surface forms collapse onto one id (the "silent id merge" bug),
    so slug collisions raise instead of quietly merging nodes.
  * continuous values never appear as tails -- they go through `Binner`.
  * anything condition-dependent (method / functional / chemical potential /
    solvent / charge state / loading) is reified as a `meas:` event; conditions
    hang off the event, never off the relation id.
"""
from __future__ import annotations

import math
import os
import re

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
MDF_HTTPS = "https://data.materialsdatafacility.org"

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slug(text: str) -> str:
    """Deterministic, lossy-but-documented id normalization."""
    return _SLUG_RE.sub("_", str(text).strip().lower()).strip("_")


def formula_slug(text: str) -> str:
    """Case-preserving slug for chemical formulas.

    Plain lowercasing is NOT injective over formulas: `BAuO3` (boron-gold oxide)
    and `BaUO3` (barium uranium oxide) both become `bauo3`, silently merging two
    unrelated compounds into one node.  This batch actually hit that pair in the
    Wolverton ABO3 set, and the injectivity assertion in `KG._register` caught
    it.  Marking every element boundary with an underscore before lowercasing
    keeps the capitalisation information that distinguishes them:

        BAuO3 -> b_au_o3        BaUO3 -> ba_u_o3
    """
    s = str(text).strip()
    marked = "".join(("_" + c) if c.isupper() else c for c in s)
    return slug(marked)


def hm_slug(text: str) -> str:
    """Slug for Hermann-Mauguin symmetry symbols (point / space groups).

    Plain `slug()` strips the leading bar of a rotoinversion axis, so `-4` and
    `4` both become `4` -- two genuinely different point groups collapsing onto
    one node.  That is a real bug this batch hit and the injectivity assertion
    caught.  Here the bar and the slash are spelled out instead.
    """
    s = str(text).strip().lower()
    s = s.replace("-", "bar").replace("/", "_over_")
    return slug(s)


def num_slug(x: float) -> str:
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "neginf"
    s = str(int(x)) if float(x).is_integer() else str(x)
    return s.replace(".", "p").replace("-", "neg")


def num_txt(x: float) -> str:
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "-inf"
    return str(int(x)) if float(x).is_integer() else str(x)


def to_float(v) -> float | None:
    """Parse a cell to float, returning None for blanks/NaN/non-numerics."""
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    s = str(v).strip()
    if s == "" or s.lower() in ("nan", "na", "n/a", "none", "-", "--"):
        return None
    try:
        f = float(s)
    except ValueError:
        return None
    return None if math.isnan(f) or math.isinf(f) else f


class Binner:
    """Continuous value -> `bin:` entity.

    `edges` is a dict property -> (list_of_edges, unit_slug, unit_text).
    Edge lists are chosen per KG and documented in that KG's harvest script:
    either physically meaningful brackets, or quantiles computed over that KG's
    own distribution (`Binner.quantile_edges`).
    """

    def __init__(self, edges: dict[str, tuple[list[float], str, str]],
                 labels: dict[str, str] | None = None):
        self.edges = edges
        # Surface form of the property, used to keep bin TEXTS unambiguous.
        # Without this, `bulk_modulus 200-300 GPa` and `shear_modulus
        # 200-300 GPa` are two different ids sharing one label, and any
        # downstream text-keyed join would silently merge them.
        self.labels = dict(labels or {})

    @staticmethod
    def quantile_edges(values, n: int = 6) -> list[float]:
        """n-quantile edges over the KG's own distribution, -inf/+inf capped.

        Deduplicated, so a spiky distribution simply yields fewer bins rather
        than empty ones.
        """
        s = pd.Series([v for v in values if v is not None]).dropna()
        qs = [s.quantile(i / n) for i in range(1, n)]
        inner = sorted({round(float(q), 6) for q in qs})
        return [-math.inf] + inner + [math.inf]

    def __call__(self, prop: str, value) -> tuple[str, str] | None:
        v = to_float(value)
        if v is None:
            return None
        edges, unit, unit_txt = self.edges[prop]
        label = self.labels.get(prop, prop.replace("_", " "))
        for lo, hi in zip(edges[:-1], edges[1:]):
            if lo <= v < hi:
                suffix = f"_{unit}" if unit else ""
                txt_suffix = f" {unit_txt}" if unit_txt else ""
                return (f"bin:{prop}_{num_slug(lo)}_{num_slug(hi)}{suffix}",
                        f"{label} {num_txt(lo)} to {num_txt(hi)}{txt_suffix}")
        return None


class KG:
    """Accumulates triples + the entity/relation side tables.

    The important safety property is in `_register`: an id may only ever carry
    ONE (text, type) pair.  In the first harvest wave several KGs silently
    merged distinct materials because `%g` truncated an int64 key or because two
    different labels slugged to the same string.  Here that raises instead.
    """

    def __init__(self, kg_id: str, doi: str = "", year=None):
        self.kg_id = kg_id
        self.doi = doi or ""
        self.year = year
        self.rows: list[dict] = []
        self.ents: dict[str, tuple[str, str]] = {}
        self.rels: dict[str, str] = {}
        self._id_of_text: dict[tuple[str, str], str] = {}

    def _register(self, eid: str, text: str, etype: str) -> None:
        text, etype = str(text), str(etype)
        assert eid and ":" in eid, f"malformed id {eid!r}"
        assert text.strip(), f"empty text for id {eid!r}"
        assert etype.strip(), f"empty type for id {eid!r}"
        prev = self.ents.get(eid)
        if prev is None:
            self.ents[eid] = (text, etype)
        elif prev != (text, etype):
            raise AssertionError(
                f"ID COLLISION: {eid!r} already means {prev!r}, now asked to "
                f"also mean {(text, etype)!r}. Two distinct records collapsed "
                f"onto one node -- fix the id scheme, do not merge silently.")
        key = (etype, text)
        seen = self._id_of_text.get(key)
        if seen is None:
            self._id_of_text[key] = eid
        elif seen != eid:
            raise AssertionError(
                f"ID NOT INJECTIVE: {key!r} maps to both {seen!r} and {eid!r}")

    def add(self, h_id, h_txt, h_ty, rid, r_txt, t_id, t_txt, t_ty,
            prov: str, *, doi: str | None = None, year=None,
            source_domain: str | None = None) -> None:
        self._register(h_id, h_txt, h_ty)
        self._register(t_id, t_txt, t_ty)
        self.rels.setdefault(rid, r_txt)
        y = self.year if year is None else year
        self.rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=str(h_txt), relation_text=r_txt, tail_text=str(t_txt),
            head_type=h_ty, tail_type=t_ty,
            source_domain=source_domain or self.kg_id,
            provenance=prov,
            year=y, doi=self.doi if doi is None else doi))

    def write(self, verbose: bool = True) -> pd.DataFrame:
        out = os.path.join(DATA_ROOT, "processed", self.kg_id)
        os.makedirs(out, exist_ok=True)
        cols = ["head_id", "relation_id", "tail_id", "head_text",
                "relation_text", "tail_text", "head_type", "tail_type",
                "source_domain", "provenance", "year", "doi"]
        df = pd.DataFrame(self.rows, columns=cols)
        assert len(df) > 0, f"{self.kg_id}: no triples built"
        # Identical rows are duplicates; same (h,r,t) with different provenance
        # is legitimate and is kept (validator treats it as a warning).
        df = df.drop_duplicates().reset_index(drop=True)
        df = df[df.head_id != df.tail_id].reset_index(drop=True)
        for c in cols[:10]:
            df[c] = df[c].astype(str)
        df["doi"] = df["doi"].fillna("").astype(str)

        used = set(df.head_id) | set(df.tail_id)
        ents = [(k, v[0], v[1]) for k, v in self.ents.items() if k in used]
        rels = [(k, v) for k, v in self.rels.items()
                if k in set(df.relation_id)]

        df.to_parquet(os.path.join(out, "triples.parquet"), index=False)
        pd.DataFrame(ents, columns=["id", "text", "type"]).sort_values(
            "id").to_csv(os.path.join(out, "entities.tsv"), sep="\t",
                         index=False)
        pd.DataFrame(sorted(rels), columns=["relation_id", "relation_text"]
                     ).to_csv(os.path.join(out, "relations.tsv"), sep="\t",
                              index=False)
        if verbose:
            print(f"[{self.kg_id}] triples={len(df):,} entities={len(ents):,} "
                  f"relations={len(rels)}")
            print(df["relation_id"].value_counts().to_string())
        return df


def fetch(rel_path: str, dest: str) -> str:
    """Report the exact anonymous-HTTPS command for a raw file; never guesses."""
    if not os.path.exists(dest):
        raise FileNotFoundError(
            f"Raw file missing at {dest}. Download once with:\n"
            f'  mkdir -p "{os.path.dirname(dest)}" && \\\n'
            f'  curl -sL "{MDF_HTTPS}/{rel_path}" -o "{dest}"')
    return dest


_ELEM_RE = re.compile(r"([A-Z][a-z]?)(\d*\.?\d*)")

# Real element symbols only -- guards against parsing 'Full Heusler' as F+u+l...
ELEMENTS = set("""H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr
Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb
Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt
Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr""".split())


def elements_of(formula: str) -> list[str]:
    """Element symbols in a formula string, order-preserving and de-duplicated."""
    out, seen = [], set()
    for sym, _amt in _ELEM_RE.findall(str(formula)):
        if sym in ELEMENTS and sym not in seen:
            seen.add(sym)
            out.append(sym)
    return out


def stride_subsample(n_total: int, cap: int) -> set[int] | None:
    """Deterministic uniform-stride index set (NOT a head slice) or None.

    Head slices bias toward whatever the file happens to be sorted by, so we
    always step across the whole file.
    """
    if n_total <= cap:
        return None
    step = n_total / cap
    return {int(i * step) for i in range(cap)}
