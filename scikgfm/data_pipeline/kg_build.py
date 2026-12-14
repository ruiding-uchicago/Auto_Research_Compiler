"""Shared builders for the 2026-07 harvest wave (mona / ani1x / orbnet_denali / psdi_*).

The important part of this module is ``IdMint``.  Earlier harvest waves silently
merged distinct scientific entities because slugification is lossy:

    BAuO3   / BaUO3            -> the same slug
    GAMMA*  / GAMMA            -> the same slug
    Sigma+  / Sigma-           -> "sigma"
    CC(=C)C.[Na+] / CC(C)C.[Na+] -> the same slug   (226 molecules lost)
    "%g"-formatted int64 hashes truncated            (239 species merged)

Every one of those is an id collision: two different source keys mapping to one
entity id.  ``IdMint`` makes that a hard AssertionError instead of a silent
merge, so a collision fails the harvest rather than corrupting the KG.
"""
from __future__ import annotations

import math
import os
import re
from collections import Counter

import numpy as np
import pandas as pd

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
        "head_type", "tail_type", "source_domain", "provenance", "year", "doi"]

_NONID = re.compile(r"[^a-z0-9]+")


def slug(text: str) -> str:
    """Lowercase ASCII slug.  LOSSY BY CONSTRUCTION -- only ever use it through
    IdMint, which will catch the collisions it creates."""
    return _NONID.sub("_", str(text).strip().lower()).strip("_")


def verbatim(text: str) -> str:
    """Id-safe but INFORMATION-PRESERVING encoding, for keys where case and
    punctuation are semantically load-bearing (SMILES, InChIKey, formulae).

    Only whitespace is removed (ids may not contain it); every other character
    survives, so ``CC(=C)C.[Na+]`` and ``CC(C)C.[Na+]`` stay distinct.
    """
    return re.sub(r"\s+", "_", str(text).strip())


class IdMint:
    """Hands out entity ids and refuses to give one id to two different keys."""

    def __init__(self) -> None:
        self._owner: dict[str, object] = {}
        self.collisions = 0

    def mint(self, prefix: str, ident: str, key: object | None = None) -> str:
        """Return ``prefix:ident``; assert it is not already owned by another key.

        ``key`` is the *source* identity (whatever was slugified). Pass it
        whenever ``ident`` was derived lossily.
        """
        eid = f"{prefix}:{ident}"
        k = ident if key is None else key
        prev = self._owner.get(eid)
        if prev is not None and prev != k:
            self.collisions += 1
            raise AssertionError(
                f"ID COLLISION: {eid!r} is already owned by {prev!r}, cannot also "
                f"mean {k!r}. Fix the id derivation -- do not merge them.")
        self._owner[eid] = k
        return eid

    def check_injective(self, pairs) -> None:
        """Assert an iterable of (source_key, entity_id) pairs is injective."""
        fwd: dict[object, str] = {}
        rev: dict[str, object] = {}
        for k, eid in pairs:
            if eid in rev and rev[eid] != k:
                raise AssertionError(f"ID COLLISION: {eid!r} <- {rev[eid]!r} and {k!r}")
            if k in fwd and fwd[k] != eid:
                raise AssertionError(f"UNSTABLE ID: {k!r} -> {fwd[k]!r} and {eid!r}")
            rev[eid] = k
            fwd[k] = eid


# ---------------------------------------------------------------------------
def _num_tok(x: float) -> str:
    """Bin edge -> id-safe token.  Uses repr, NOT '%g': '%g' silently truncates
    to 6 significant digits, which is how a previous wave merged 239 species."""
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "neginf"
    if float(x).is_integer() and abs(x) < 1e15:
        s = str(int(x))
    else:
        s = repr(float(x))
    return s.replace("-", "m").replace(".", "p").replace("+", "p")


def _num_txt(x: float) -> str:
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "-inf"
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


def _sig3(x: float) -> float:
    if x == 0 or not np.isfinite(x):
        return 0.0
    return float(f"{x:.3g}")


class Binner:
    """Quantile binner fitted on a full distribution; emits (bin_id, bin_text).

    Edges are rounded to 3 significant figures for readable labels and then
    de-duplicated, so a spiky distribution yields fewer than ``n_bins`` bins
    rather than two bins with identical edges.
    """

    def __init__(self, prop: str, unit_id: str, unit_text: str,
                 values: np.ndarray, n_bins: int = 5) -> None:
        self.prop = prop
        self.unit_id = unit_id
        self.unit_text = unit_text
        v = np.asarray(values, dtype=float)
        v = v[np.isfinite(v)]
        if v.size == 0:
            raise ValueError(f"no finite values to fit bins for {prop!r}")
        qs = np.percentile(v, np.linspace(0, 100, n_bins + 1)[1:-1])
        self.edges = sorted({_sig3(q) for q in qs})

    def __call__(self, value: float) -> tuple[str, str]:
        i = int(np.searchsorted(self.edges, value, side="right"))
        lo = self.edges[i - 1] if i > 0 else None
        hi = self.edges[i] if i < len(self.edges) else None
        p, u, ut = self.prop, self.unit_id, self.unit_text
        if lo is None:
            bid, btx = f"bin:{p}_lt_{_num_tok(hi)}", f"{p.replace('_', ' ')} < {_num_txt(hi)}"
        elif hi is None:
            bid, btx = f"bin:{p}_gt_{_num_tok(lo)}", f"{p.replace('_', ' ')} > {_num_txt(lo)}"
        else:
            bid = f"bin:{p}_{_num_tok(lo)}_{_num_tok(hi)}"
            btx = f"{p.replace('_', ' ')} {_num_txt(lo)} to {_num_txt(hi)}"
        if u:
            bid += f"_{u}"
        if ut:
            btx += f" {ut}"
        return bid, btx


class FixedBinner:
    """Binner on explicit, physically meaningful edges (decades, standard ranges)."""

    def __init__(self, prop: str, unit_id: str, unit_text: str, edges: list[float]) -> None:
        self.prop, self.unit_id, self.unit_text = prop, unit_id, unit_text
        self.edges = list(edges)

    def __call__(self, value: float) -> tuple[str, str] | None:
        if value is None or not np.isfinite(value):
            return None
        for lo, hi in zip(self.edges[:-1], self.edges[1:]):
            if lo <= value < hi:
                bid = f"bin:{self.prop}_{_num_tok(lo)}_{_num_tok(hi)}"
                btx = f"{self.prop.replace('_', ' ')} {_num_txt(lo)} to {_num_txt(hi)}"
                if self.unit_id:
                    bid += f"_{self.unit_id}"
                if self.unit_text:
                    btx += f" {self.unit_text}"
                return bid, btx
        return None


def count_bin(prop: str, n: int, edges: list[int], unit: str) -> tuple[str, str]:
    """Integer-count bin with open-ended top bucket, e.g. 'conformer count 20 to 99 frames'."""
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= n < hi:
            return (f"bin:{prop}_{lo}_{hi - 1}_{slug(unit)}",
                    f"{prop.replace('_', ' ')} {lo} to {hi - 1} {unit}")
    lo = edges[-1]
    return f"bin:{prop}_{lo}_plus_{slug(unit)}", f"{prop.replace('_', ' ')} {lo}+ {unit}"


def hill_formula(counts) -> str:
    """Hill-notation formula from an element->count mapping."""
    c = Counter(counts)
    out = ""
    for el in ("C", "H"):
        if c.get(el):
            out += el + (str(c[el]) if c[el] > 1 else "")
    for el in sorted(k for k in c if k not in ("C", "H")):
        out += el + (str(c[el]) if c[el] > 1 else "")
    return out


# ---------------------------------------------------------------------------
class KGWriter:
    """Accumulates triples + the entity/relation side tables, then writes the
    three deliverable files.  Enforces the schema so a KG cannot ship malformed.
    """

    def __init__(self, source_domain: str, year=None, doi: str = "") -> None:
        self.source_domain = source_domain
        self.year = year
        self.doi = doi
        self.rows: list[tuple] = []
        self.ent: dict[str, tuple[str, str]] = {}
        self.rels: dict[str, str] = {}

    def add_entity(self, eid: str, text: str, etype: str) -> None:
        self.ent.setdefault(eid, (text, etype))

    def emit(self, h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty,
             prov, year=None, doi=None) -> None:
        if h_id == t_id:
            return                      # never emit a self-loop
        self.add_entity(h_id, h_txt, h_ty)
        self.add_entity(t_id, t_txt, t_ty)
        self.rels.setdefault(rid, rtxt)
        self.rows.append((h_id, rid, t_id, h_txt, rtxt, t_txt, h_ty, t_ty,
                          self.source_domain, prov,
                          self.year if year is None else year,
                          self.doi if doi is None else doi))

    def write(self, outdir: str) -> pd.DataFrame:
        os.makedirs(outdir, exist_ok=True)
        df = pd.DataFrame(self.rows, columns=COLS).drop_duplicates().reset_index(drop=True)
        assert len(df) > 0, "no triples built"
        for c in COLS:
            if c == "year":
                continue
            df[c] = df[c].astype(str)
            assert df[c].notna().all(), f"nulls in {c}"
        if df["year"].isna().all():
            df = df.drop(columns=["year"])
        else:
            df["year"] = df["year"].astype("int64")
        df.to_parquet(os.path.join(outdir, "triples.parquet"), index=False)

        ents = pd.unique(pd.concat([df.head_id, df.tail_id], ignore_index=True))
        e = pd.DataFrame([(k, self.ent[k][0], self.ent[k][1]) for k in ents],
                         columns=["id", "text", "type"]).sort_values("id")
        assert e.id.duplicated().sum() == 0
        e.to_csv(os.path.join(outdir, "entities.tsv"), sep="\t", index=False)
        r = pd.DataFrame(sorted((k, v) for k, v in self.rels.items()
                                if k in set(df.relation_id)),
                         columns=["relation_id", "relation_text"])
        r.to_csv(os.path.join(outdir, "relations.tsv"), sep="\t", index=False)

        print(f"[{self.source_domain}] triples={len(df):,} entities={len(e):,} "
              f"relations={len(r)}")
        print(df.relation_id.value_counts().to_string())
        return df
