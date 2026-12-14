"""Phase 0 harvest -- Sander compilation of Henry's law constants (id="henry_sander").

Source
------
R. Sander: "Compilation of Henry's law constants (version 5.0.0) for water as
solvent", Atmos. Chem. Phys. 23, 10901-12440 (2023).
    primary DOI : 10.5194/acp-23-10901-2023
    data site   : https://www.henrys-law.org/henry/  (Rolf Sander, MPI for Chemistry, Mainz)
    file        : https://www.henrys-law.org/henry_data/henry_5.0.0_sql.zip  (991,424 B)
                  -> henry-5.0.0.sql (22,139,462 B), a PostgreSQL dump

Scale, as stated by the source itself: "A compilation of 46434 Henry's law
constants for 10173 organic and inorganic species in water was collected from 995
references by Sander (2023)."  The dump reproduces exactly those counts.

LICENSE -- read from the publisher's article record, not assumed [verified 2026-07-18]:
    https://acp.copernicus.org/articles/23/10901/2023/
    "(c) Author(s) 2023. This work is distributed under the Creative Commons
     Attribution 4.0 License."
    and, site-wide: "All site content, except where otherwise noted, is licensed
     under the Creative Commons Attribution 4.0 License."
The compilation IS the article -- ACP published the whole 1,540-page table set as
the paper -- and henrys-law.org is the same author's machine-readable rendering of
it.  CC-BY-4.0 permits redistribution of derived data with attribution.

Download once with:
    mkdir -p data/raw/henry_sander && cd data/raw/henry_sander
    curl -sSL -O "https://www.henrys-law.org/henry_data/henry_5.0.0_sql.zip"
    unzip -o henry_5.0.0_sql.zip

Why this KG and not "psdi_props"
--------------------------------
This dataset was reached via the PSDI Physical Chemistry Properties collection,
which aggregates it as the ``Sander2023`` source.  PSDI itself was NOT harvested:
its shipped per-dataset READMEs say "License: To be confirmed (TBC)" while the
repo root claims CC-BY-4.0, its GitHub repo carries no license file, and its
largest melting/boiling-point input (AAT Bioquest) forbids redistribution
outright.  Sander is the part of that collection with an unambiguous CC-BY-4.0
license, its own DOI, and its own independent collection process, so it ships as
its own KG.  See the harvest report for the full lineage audit.

KG model -- MEASUREMENT EVENTS ARE REIFIED
------------------------------------------
The database holds MANY independent literature values for the same species (e.g.
oxygen has dozens), each with its own determination method and its own reference,
and each optionally with its own temperature dependence.  A single
``has_henry_constant`` edge per species would silently pick a winner and throw
away the disagreement, and baking method or reference into the relation id would
explode the vocabulary.  So each row of the ``henry`` table becomes an event:

    mol:<inchikey>  --has_measurement-->              meas:henry_<row>
    meas:henry_<row> --measures_property-->           class:henrys_law_solubility_constant
    meas:henry_<row> --has_value_bin-->               bin:henry_hscp_1em4_1em3_mol_m3_pa
    meas:henry_<row> --determined_by_method-->        class:henry_value_type_m
    meas:henry_<row> --has_temperature_dependence_bin--> bin:...        (when present)
    meas:henry_<row> --reported_in-->                 ref:<bibtexkey>
    ref:<bibtexkey>  --has_publication_doi-->         id:<doi>          (when present)

Species-level facts are unconditional -> plain triples:
    mol:<inchikey> --contains_element-->      elem:o
    mol:<inchikey> --has_molecular_formula--> formula:o2
    mol:<inchikey> --in_chemical_subcategory--> class:subcat_...
    class:subcat_... --in_chemical_category--> class:cat_...
    mol:<inchikey> --has_cas_number-->        id:cas_7782_44_7

The 11 method codes (M, V, Q, L, X, C, T, R, E, W, ?) are Sander's own
classification of how a value was obtained.  Their legend is printed in the ACP
article but is NOT present in the machine-readable distribution, so they are
carried through as opaque codes with neutral labels rather than being given
invented expansions.  Their distribution over the 46,434 values is:
    Q 28,735 · V 4,888 · M 3,791 · ? 3,591 · X 2,467 · L 1,966 · C 417 · T 294 ·
    R 109 · E 104 · W 72

Binning
-------
H(s,cp) spans ~20 orders of magnitude, so it is binned by DECADE of log10 -- the
physically meaningful choice for a quantity that is always quoted in scientific
notation.  The temperature dependence -d(ln H)/d(1/T) is in K and is binned on
fixed, readable brackets.  No raw float is ever a tail.

No subsampling: the whole compilation is well under the 2M cap.

Run:
    python -m data_pipeline.harvest_henry_sander
"""
from __future__ import annotations

import html
import math
import os
import re
from collections import Counter

from data_pipeline.kg_build import FixedBinner, IdMint, KGWriter, slug, verbatim

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "henry_sander")
PROC = os.path.join(DATA_ROOT, "processed", "henry_sander")
SQL = os.path.join(RAW, "henry-5.0.0.sql")

SOURCE_DOMAIN = "henry_sander"
DOI = "10.5194/acp-23-10901-2023"
YEAR = 2023

# H(s,cp) in mol/(m^3 Pa): decade bins over the ~20 decades the data spans.
LOG_EDGES = [-math.inf, -8, -6, -5, -4, -3, -2, -1, 0, 1, 2, 3, math.inf]
TDEP = FixedBinner("henry_temperature_dependence", "k", "K",
                   [-math.inf, 0, 500, 1000, 1500, 2000, 3000, 5000, math.inf])

_TAG = re.compile(r"<[^>]+>")
_MINUS = {"−": "-", "–": "-", "—": "-", " ": " "}


def _plain(s: str) -> str:
    """HTML-encoded source field -> plain text ('H<sub>2</sub>' -> 'H2')."""
    s = html.unescape(s or "")
    for k, v in _MINUS.items():
        s = s.replace(k, v)
    s = _TAG.sub("", s)
    return re.sub(r"\s+", " ", s).strip()


def _sci(s: str) -> float | None:
    """'7.8&times;10<sup>&#8722;6</sup>' -> 7.8e-6 ; '' -> None."""
    t = html.unescape(s or "")
    for k, v in _MINUS.items():
        t = t.replace(k, v)
    if not t.strip():
        return None
    # exponent lives inside <sup>...</sup>
    exp = 0
    m = re.search(r"<sup>\s*(-?\d+)\s*</sup>", t)
    if m:
        exp = int(m.group(1))
        t = t[:m.start()]
    t = _TAG.sub("", t)
    t = t.replace("×", "x").replace("&times;", "x")
    m = re.match(r"\s*(-?[\d.]+)\s*(?:x\s*10)?\s*$", t)
    if not m:
        return None
    try:
        v = float(m.group(1)) * (10.0 ** exp)
    except ValueError:
        return None
    return v if math.isfinite(v) and v > 0 else None


def _value_bin(v: float) -> tuple[str, str]:
    lg = math.log10(v)
    for lo, hi in zip(LOG_EDGES[:-1], LOG_EDGES[1:]):
        if lo <= lg < hi:
            def tok(x):
                return "neginf" if x == -math.inf else ("inf" if x == math.inf
                                                        else str(int(x)).replace("-", "m"))

            def txt(x):
                return "0" if x == -math.inf else ("inf" if x == math.inf else f"1e{int(x)}")
            return (f"bin:henry_hscp_1e{tok(lo)}_1e{tok(hi)}_mol_m3_pa",
                    f"Henry's law constant {txt(lo)} to {txt(hi)} mol/(m3 Pa)")
    raise AssertionError(f"unbinnable Henry value {v}")


# --------------------------------------------------------------------------
# SQL dump parsing.  Values are single-quoted with '' as the escape; species and
# literature are referenced by "(SELECT id from <t> WHERE <col>='<key>')".
# --------------------------------------------------------------------------
_STMT = re.compile(r"INSERT INTO (\w+)\s*\(([^)]*)\)\s*VALUES\s*\((.*?)\);\n", re.S)


def _split_values(body: str) -> list[str]:
    """Split a VALUES tuple on top-level commas, honouring quotes and nesting."""
    out, cur, depth, i, inq = [], [], 0, 0, False
    while i < len(body):
        ch = body[i]
        if inq:
            if ch == "'":
                if i + 1 < len(body) and body[i + 1] == "'":
                    cur.append("'")
                    i += 2
                    continue
                inq = False
            else:
                cur.append(ch)
        else:
            if ch == "'":
                inq = True
            elif ch == "(":
                depth += 1
                cur.append(ch)
            elif ch == ")":
                depth -= 1
                cur.append(ch)
            elif ch == "," and depth == 0:
                out.append("".join(cur).strip())
                cur = []
            else:
                cur.append(ch)
        i += 1
    out.append("".join(cur).strip())
    return out


_SEL = re.compile(r"SELECT id from (\w+) WHERE (\w+)=", re.I)


def _ref_key(tok: str) -> str | None:
    """'(SELECT id from species WHERE iupac='hydrogen')' -> 'hydrogen'."""
    if not _SEL.search(tok):
        return None
    m = re.search(r"WHERE\s+\w+\s*=\s*(.*)\)\s*$", tok, re.S)
    if not m:
        return None
    return m.group(1).strip()


def harvest_henry_sander() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(SQL):
        raise FileNotFoundError(f"missing {SQL} -- see the download command in this file's docstring")

    text = open(SQL, errors="replace").read()

    categories: dict[str, str] = {}        # catname -> catname
    subcats: dict[str, str] = {}           # subcatname -> catname
    species: dict[str, dict] = {}          # iupac -> row
    literature: dict[str, dict] = {}       # bibtexkey -> row
    henry: list[dict] = []

    last_cat = None
    for m in _STMT.finditer(text):
        tbl, cols, body = m.group(1), [c.strip() for c in m.group(2).split(",")], m.group(3)
        vals = _split_values(body)
        if tbl == "categories":
            last_cat = vals[0]
            categories[last_cat] = last_cat
        elif tbl == "subcategories":
            subcats[vals[0]] = _ref_key(vals[1]) or last_cat or ""
        elif tbl == "species":
            d = dict(zip(cols, vals))
            d["subcat"] = _ref_key(vals[5]) or ""
            species[d["iupac"]] = d
        elif tbl == "literature":
            d = dict(zip(cols, vals))
            literature[d["bibtexkey"]] = d
        elif tbl == "henry":
            henry.append(dict(Hominus=vals[0], mindHR=vals[1], htype=vals[2],
                              species=_ref_key(vals[3]) or "",
                              lit=_ref_key(vals[4]) or ""))

    print(f"[henry_sander] parsed: categories={len(categories)} subcategories={len(subcats)} "
          f"species={len(species)} literature={len(literature)} henry_values={len(henry)}")
    assert len(species) == 10173, f"expected 10173 species, got {len(species)}"
    assert len(henry) == 46434, f"expected 46434 values, got {len(henry)}"

    kg = KGWriter(SOURCE_DOMAIN, year=YEAR, doi=DOI)
    mint = IdMint()
    kg.add_entity("class:henrys_law_solubility_constant",
                  "Henry's law solubility constant H(s,cp)", "Class")

    # ---- species ids: InChIKey when available, else the (unique) IUPAC name --
    sp_id: dict[str, str] = {}
    sp_txt: dict[str, str] = {}
    stat = Counter()
    for iupac, d in species.items():
        ikey = _plain(d.get("inchikey", "")).upper()
        name = _plain(iupac)
        if re.match(r"^[A-Z]{14}-[A-Z]{10}-[A-Z]$", ikey):
            eid = mint.mint("mol", ikey.lower(), ikey)   # uppercase-only -> injective
            stat["species_by_inchikey"] += 1
        else:
            # no InChIKey: fall back to the IUPAC name, which the dump itself uses
            # as a primary key (verified: 10,173 rows, 10,173 distinct names).
            eid = mint.mint("mol", f"sander_{verbatim(name)}", ("iupac", name))
            stat["species_by_name"] += 1
        sp_id[iupac] = eid
        sp_txt[iupac] = name or ikey

    for iupac, d in species.items():
        m_id, m_txt = sp_id[iupac], sp_txt[iupac]
        prov = f"henry_sander#species/{iupac}"
        formula = _plain(d.get("formula", ""))
        if formula:
            kg.emit(m_id, m_txt, "Molecule", "has_molecular_formula", "has molecular formula",
                    f"formula:{slug(formula)}", formula, "Formula", prov)
            for sym in dict.fromkeys(s for s, _n in re.findall(r"([A-Z][a-z]?)(\d*)", formula)):
                kg.emit(m_id, m_txt, "Molecule", "contains_element", "contains element",
                        f"elem:{sym.lower()}", sym, "Element", prov)
        cas = _plain(d.get("casrn", ""))
        if cas:
            kg.emit(m_id, m_txt, "Molecule", "has_cas_number", "has CAS number",
                    f"id:cas_{slug(cas)}", cas, "Identifier", prov)
        sub = _plain(d.get("subcat", ""))
        if sub:
            kg.emit(m_id, m_txt, "Molecule", "in_chemical_subcategory", "in chemical subcategory",
                    f"class:subcat_{slug(sub)}", sub, "Class", prov)

    for sub, cat in subcats.items():
        s, c = _plain(sub), _plain(cat)
        if s and c:
            kg.emit(f"class:subcat_{slug(s)}", s, "Class",
                    "in_chemical_category", "in chemical category",
                    f"class:cat_{slug(c)}", c, "Class", "henry_sander#subcategories")

    # ---- literature -> reference nodes --------------------------------------
    for key, d in literature.items():
        r_id = mint.mint("ref", f"sander_{verbatim(key)}", ("bibtexkey", key))
        r_txt = _plain(d.get("quotation", "")) or key
        doi = _plain(d.get("doi", ""))
        if not doi:
            m = re.search(r"doi\.org/([^\s\"<]+)", d.get("bibliography", ""))
            doi = m.group(1) if m else ""
        d["_id"], d["_txt"], d["_doi"] = r_id, r_txt, doi
        if doi:
            kg.emit(r_id, r_txt, "Reference", "has_publication_doi", "has publication DOI",
                    f"id:doi_{slug(doi)}", doi, "Identifier",
                    f"henry_sander#literature/{key}", doi=doi)

    # ---- the 46,434 measurement events --------------------------------------
    for i, h in enumerate(henry):
        sp = h["species"]
        if sp not in sp_id:
            stat["drop_unknown_species"] += 1
            continue
        v = _sci(h["Hominus"])
        if v is None:
            stat["drop_no_value"] += 1
            continue
        m_id, m_txt = sp_id[sp], sp_txt[sp]
        lit = literature.get(h["lit"])
        doi = lit["_doi"] if lit else ""
        prov = f"henry_sander#henry/{i}"
        ev = f"meas:henry_{i:06d}"
        ev_txt = f"Henry's law constant for {m_txt} (Sander 2023 entry {i})"

        kg.emit(m_id, m_txt, "Molecule", "has_measurement", "has measurement",
                ev, ev_txt, "Measurement", prov, doi=doi)
        kg.emit(ev, ev_txt, "Measurement", "measures_property", "measures property",
                "class:henrys_law_solubility_constant",
                "Henry's law solubility constant H(s,cp)", "Class", prov, doi=doi)
        b = _value_bin(v)
        kg.emit(ev, ev_txt, "Measurement", "has_value_bin", "has value bin",
                b[0], b[1], "Bin", prov, doi=doi)
        code = _plain(h["htype"]) or "?"
        kg.emit(ev, ev_txt, "Measurement", "determined_by_method", "determined by method",
                f"class:henry_value_type_{slug(code) or 'unknown'}",
                f"Henry's law value type {code} (Sander 2023 classification)",
                "Class", prov, doi=doi)
        td = _plain(h["mindHR"])
        if td:
            try:
                bb = TDEP(float(td))
            except ValueError:
                bb = None
            if bb:
                kg.emit(ev, ev_txt, "Measurement", "has_temperature_dependence_bin",
                        "has temperature dependence bin", bb[0], bb[1], "Bin", prov, doi=doi)
                stat["with_tdep"] += 1
        if lit:
            kg.emit(ev, ev_txt, "Measurement", "reported_in", "reported in",
                    lit["_id"], lit["_txt"], "Reference", prov, doi=doi)
        stat["events"] += 1

    print("[henry_sander] " + " · ".join(f"{k}={v:,}" for k, v in sorted(stat.items())))
    kg.write(PROC)


if __name__ == "__main__":
    harvest_henry_sander()
