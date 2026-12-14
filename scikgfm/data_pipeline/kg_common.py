"""Shared helpers for the 2026-07 chemistry<->biology bridge harvests
(globi, lotus, coconut, epa_dsstox, epa_ecotox, epa_toxcast).

Everything here exists to make the six harvests agree on the things the harvest conventions
cares about -- id normalization, binning, the 10 required columns, and the two
failure modes that cost us molecules in the first wave:

  * SILENT ID MERGES.  `%g`-formatted int64 keys and slugged SMILES collided and
    quietly fused distinct entities.  `EntityTable.assert_injective` makes any
    many-to-one source-key -> id map a hard error instead of a silent loss.
  * TEXT THAT BREAKS entities.tsv.  A tab or newline inside a name silently shifts
    TSV columns.  `clean_text` strips them at the single point where every label
    enters the graph.
"""
from __future__ import annotations

import hashlib
import os
import re

import pandas as pd

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance"]

# Element symbols, longest-first so "Cl" wins over "C".
_ELEMENTS = [
    "Uuo", "Uus", "Uup", "Uut", "Uub", "Rg", "Ds", "Mt", "Hs", "Bh", "Sg", "Db",
    "Rf", "Lr", "No", "Md", "Fm", "Es", "Cf", "Bk", "Cm", "Am", "Pu", "Np", "Pa",
    "Th", "Ac", "Ra", "Fr", "Rn", "At", "Po", "Bi", "Pb", "Tl", "Hg", "Au", "Pt",
    "Ir", "Os", "Re", "Ta", "Hf", "Lu", "Yb", "Tm", "Er", "Ho", "Dy", "Tb", "Gd",
    "Eu", "Sm", "Pm", "Nd", "Pr", "Ce", "La", "Ba", "Cs", "Xe", "Te", "Sb", "Sn",
    "In", "Cd", "Ag", "Pd", "Rh", "Ru", "Tc", "Mo", "Nb", "Zr", "Rb", "Kr", "Br",
    "Se", "As", "Ge", "Ga", "Zn", "Cu", "Ni", "Co", "Fe", "Mn", "Cr", "Ti", "Ca",
    "Sc", "Ar", "Cl", "Si", "Al", "Mg", "Na", "Ne", "Li", "Be", "He",
    "W", "V", "Y", "U", "S", "P", "O", "N", "K", "I", "H", "F", "C", "B",
]
_FORMULA_RE = re.compile("(" + "|".join(_ELEMENTS) + r")(\d*)")


def clean_text(v, limit: int = 300) -> str:
    """Human-readable surface form, guaranteed safe for a TSV cell."""
    s = "" if v is None else str(v)
    s = s.replace("\t", " ").replace("\r", " ").replace("\n", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def slug(text) -> str:
    """Deterministic id body: lowercase, whitespace -> '_', punctuation dropped.

    Never returns "" (an empty id body would produce the invalid id "prefix:").
    """
    t = clean_text(text).lower()
    t = re.sub(r"\s+", "_", t)
    t = re.sub(r"[^a-z0-9._+()\-]", "", t)
    t = re.sub(r"_+", "_", t).strip("_")
    if not t:
        # keep it deterministic and traceable rather than dropping the row
        t = "x" + hashlib.sha1(clean_text(text).encode()).hexdigest()[:10]
    return t


# --------------------------------------------------------------------------- bins
def bin_value(v, edges: list[float]) -> tuple[float | None, float | None] | None:
    """Map a number onto (lo, hi) using FIXED edges. Open-ended at both extremes.

    Returns None for missing / non-numeric input -- callers must not emit a triple.
    """
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if x != x:                       # NaN
        return None
    if x < edges[0]:
        return (None, edges[0])
    for lo, hi in zip(edges, edges[1:]):
        if lo <= x < hi:
            return (lo, hi)
    return (edges[-1], None)


def BIN_LABEL(lo, hi, fmt: str = "{:.0f}") -> str:
    """Id body for a bin entity: 'lt_200' / '200_300' / 'gt_1500'."""
    def f(x):
        return fmt.format(x).replace("-", "neg").replace(".", "p")
    if lo is None:
        return f"lt_{f(hi)}"
    if hi is None:
        return f"gt_{f(lo)}"
    return f"{f(lo)}_{f(hi)}"


def bin_text(lo, hi, unit: str, fmt: str = "{:.0f}") -> str:
    if lo is None:
        return f"<{fmt.format(hi)} {unit}"
    if hi is None:
        return f">{fmt.format(lo)} {unit}"
    return f"{fmt.format(lo)}-{fmt.format(hi)} {unit}"


# ---------------------------------------------------------------------- chemistry
def elements_from_formula(formula: str) -> list[str]:
    """Element symbols in a molecular formula, in first-occurrence order."""
    s = clean_text(formula)
    if not s or not re.match(r"^[A-Za-z0-9()\[\].+\-]+$", s):
        return []
    out, seen = [], set()
    for sym, _ in _FORMULA_RE.findall(s):
        if sym not in seen:
            seen.add(sym)
            out.append(sym)
    return out


def add_element_triples(add, mol_id: str, mol_text: str, formula: str,
                        prov: str, skip: set[str] | None = None) -> int:
    """`mol --contains_element--> elem:x` for each element in the formula.

    `skip` normally holds {"C","H"}: they occur in essentially every organic
    structure, so those edges carry no signal and just inflate the graph.
    """
    skip = skip or set()
    n = 0
    for el in elements_from_formula(formula):
        if el in skip:
            continue
        add(mol_id, "contains_element", f"elem:{el.lower()}", mol_text,
            "contains element", el, "Molecule", "Element", prov)
        n += 1
    return n


# ------------------------------------------------------------------- entity table
class EntityTable:
    """Accumulates id -> (text, type), first writer wins, and guards injectivity."""

    def __init__(self):
        self._e: dict[str, tuple[str, str]] = {}

    def put(self, eid: str, text, etype: str) -> None:
        if eid not in self._e:
            self._e[eid] = (clean_text(text) or eid, clean_text(etype))

    def assert_injective(self, mapping: dict, what: str) -> None:
        """Fail loudly if two distinct source keys were assigned the same id.

        This is the first-wave bug (int64 keys through `%g`, slugged SMILES) that
        silently merged 226 molecules.  A collision here means the id scheme is
        wrong -- do not "fix" it by deduplicating downstream.
        """
        rev: dict[str, list] = {}
        for k, v in mapping.items():
            rev.setdefault(v, []).append(k)
        clashes = {v: ks for v, ks in rev.items() if len(ks) > 1}
        if clashes:
            ex = list(clashes.items())[:5]
            raise AssertionError(
                f"ID INJECTIVITY VIOLATED for {what}: {len(clashes)} id(s) claimed by "
                f"multiple source keys, e.g. {ex}")
        print(f"[assert] id injectivity OK for {what} ({len(mapping):,} keys)")

    def assert_text_ids_injective(self, name_to_id: dict, what: str) -> int:
        """Injectivity check for ids slugged from FREE TEXT (taxon and species names).

        `assert_injective` is the right test when the source key is a real identifier
        (a DTXSID, an aeid, a COCONUT id): any collision there is a bug.  It is the
        WRONG test for names, because slugging names is *supposed* to merge spelling
        variants -- GloBI alone carries "Citrus aurantium"/"Citrus x aurantium",
        "wild bees"/"wild_bees", "Beetle"/"beetle", "? aster"/"aster".  Asserting raw
        injectivity there fails on correct behaviour and teaches you to ignore it.

        So we test the invariant that actually matters: two names may share an id ONLY
        if they are the same name up to case, whitespace and punctuation.  If two names
        with genuinely different alphanumeric content collide -- a real merge, e.g. a
        typo'd species -- that still raises.  Returns the number of variants merged.
        """
        def norm(s):
            return re.sub(r"[^a-z0-9]", "", str(s).lower())

        by_id: dict[str, set] = {}
        for name, i in name_to_id.items():
            by_id.setdefault(i, set()).add(norm(name))
        clashes = {i: v for i, v in by_id.items() if len(v) > 1}
        if clashes:
            raise AssertionError(
                f"ID INJECTIVITY VIOLATED for {what}: {len(clashes)} id(s) shared by "
                f"names that differ by more than case/punctuation, e.g. "
                f"{list(clashes.items())[:5]}")
        merged = len(name_to_id) - len(by_id)
        print(f"[assert] id injectivity OK for {what} ({len(name_to_id):,} names -> "
              f"{len(by_id):,} ids; {merged:,} case/punctuation variant(s) merged)")
        return merged

    def frame(self, keep: set[str] | None = None) -> pd.DataFrame:
        items = self._e.items() if keep is None else ((k, v) for k, v in self._e.items() if k in keep)
        return (pd.DataFrame([(k, v[0], v[1]) for k, v in items],
                             columns=["id", "text", "type"])
                .sort_values("id").reset_index(drop=True))


# ----------------------------------------------------------------------- finalize
def deterministic_subsample(df: pd.DataFrame, cap: int, seed: str) -> pd.DataFrame:
    """Uniform, reproducible, NON-head subsample down to `cap` rows.

    harvest conventions §6 caps a single KG at ~2M triples.  A head slice would bias the
    graph towards whatever the source happened to sort first (one taxon, one assay).
    Instead we give every row a stable keyed hash, sort by it -- which is a uniformly
    random permutation that depends only on the row and the seed, never on position
    or on how many rows there are -- and keep the first `cap`.  Same input, same seed,
    same output, on any machine.
    """
    if len(df) <= cap:
        return df
    key = (df.head_id + "\x1f" + df.relation_id + "\x1f" + df.tail_id + "\x1f" + seed)
    h = key.map(lambda s: hashlib.blake2b(s.encode(), digest_size=8).digest())
    order = h.argsort(kind="stable")
    out = df.iloc[order[:cap]].sort_index()
    print(f"[cap] deterministic uniform subsample {len(df):,} -> {len(out):,} "
          f"(seed={seed!r}, blake2b keyed hash order)")
    return out


def finalize(rows: list[dict], ents: EntityTable, proc: str, kg: str,
             extra: dict | None = None, cap: int = 2_000_000,
             with_year: bool = False) -> dict:
    """Build the three deliverables and print the stats block for the report."""
    cols = COLS + (["year"] if with_year else []) + ["doi"]
    df = pd.DataFrame(rows, columns=cols)

    for c in COLS:
        df[c] = df[c].fillna("").astype(str)
    df["doi"] = df["doi"].fillna("").astype(str)      # '' when unknown, never null

    before = len(df)
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"], keep="first")
    df = df[df.head_id != df.tail_id]
    df = deterministic_subsample(df, cap, seed=kg).reset_index(drop=True)

    used = set(df.head_id) | set(df.tail_id)
    ent_df = ents.frame(keep=used)
    rel_df = (df[["relation_id", "relation_text"]].drop_duplicates()
              .sort_values("relation_id").reset_index(drop=True))

    # ---- invariants the validator will check, asserted here so failures are local
    assert ent_df.id.duplicated().sum() == 0, "duplicate ids in entities.tsv"
    assert len(used - set(ent_df.id)) == 0, "entity in triples missing from entities.tsv"
    assert df.duplicated().sum() == 0, "fully-identical duplicate rows"
    for c in COLS:
        assert df[c].map(lambda v: isinstance(v, str) and v != "").all(), \
            f"{c} has empty/non-str values"

    os.makedirs(proc, exist_ok=True)
    df.to_parquet(os.path.join(proc, "triples.parquet"), index=False)
    ent_df.to_csv(os.path.join(proc, "entities.tsv"), sep="\t", index=False)
    rel_df.to_csv(os.path.join(proc, "relations.tsv"), sep="\t", index=False)

    stats = dict(extra or {})
    stats.update(n_rows_built=before, n_triples=len(df), n_entities=len(ent_df),
                 n_relations=len(rel_df))
    print(f"[build] {stats}")
    print("[build] entity types:", ent_df["type"].value_counts().to_dict())
    print("[build] relations:", rel_df.relation_id.tolist())
    return stats
