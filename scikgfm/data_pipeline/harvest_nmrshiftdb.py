"""Phase 0 harvest — nmrshiftdb2 NMR-spectra knowledge graph (id="nmrshiftdb").

Source
------
nmrshiftdb2 open bulk data (SourceForge project ``nmrshiftdb2``):
    https://sourceforge.net/projects/nmrshiftdb2/files/data/nmrshiftdb2withsignals.sd
A ~159 MB SDF ("with signals") of 58 187 records: each record is one measured
spectrum attached to a molecular structure, carrying per-atom assigned chemical
shifts.  Open content (nmrshiftdb2 is an open, community NMR database).

Cached raw file (re-used on retry):
    data/raw/nmrshiftdb/nmrshiftdb2withsignals.sd

Record structure (SDF property tags):
    <nmrshiftdb2 ID>       integer record id            -> provenance
    <InChI> / <InChI key>  canonical structure          -> molecule identity + formula
    <Spectrum 13C n>       "shift;intensityMult;atomidx| ..." (n = spectrum index)
    <Spectrum 1H n>        "shift;intensity;atomidx| ..."
    <Solvent>              "0:Chloroform-D1 (CDCl3) 1:..." (index-prefixed)
No bibliographic fields are present in the SDF, so year/doi = "" (no fabrication).

KG model (entity-attribute-value + relational)
----------------------------------------------
Molecule keyed by InChIKey (falls back to record id when absent):
    (molecule)-[measured_in_solvent]->(Solvent)
    (molecule)-[has_13C_shift]->(ShiftRegion)     # per chemically-named 13C region
    (molecule)-[has_1H_shift]->(ShiftRegion)      # per chemically-named 1H region
    (molecule)-[has_<nuc>_shift]->(ShiftRegion)   # other nuclei, coarse ppm buckets
    (molecule)-[has_molecular_formula]->(Formula) # parsed from InChI
Continuous per-atom shifts are binned into readable spectral regions (a real KG
of which shift regions each molecule exhibits, not a raw signal dump).

Representative subset: full molecules are aggregated, then molecules are
sampled (seeded) so the KG lands in the 5k-200k target band (~120k triples)
instead of dumping the whole 58k-spectrum database.

Outputs (additive; only touches data/{raw,processed}/nmrshiftdb/):
    data/processed/nmrshiftdb/triples.parquet   (12 cols)
    data/processed/nmrshiftdb/entities.tsv
    data/processed/nmrshiftdb/relations.tsv

Run:
    python -m data_pipeline.harvest_nmrshiftdb
"""
from __future__ import annotations

import os
import random
import re

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "nmrshiftdb")
PROC = os.path.join(DATA_ROOT, "processed", "nmrshiftdb")

_SDF_URL = ("https://sourceforge.net/projects/nmrshiftdb2/files/data/"
            "nmrshiftdb2withsignals.sd/download")
_SDF = os.path.join(RAW, "nmrshiftdb2withsignals.sd")

SOURCE_DOMAIN = "nmrshiftdb"
TARGET_TRIPLES = 120_000        # representative-subset ceiling
SEED = 20260703

# Nuclei we ingest (mass-number + element symbol); pseudo-experiments
# (APT, DEPT135, DEPTQ, J, Cyclic) are dropped.
_NUCLEI = {
    "1H", "13C", "31P", "19F", "11B", "15N", "17O", "29Si", "195Pt", "73Ge", "33S",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _slug(text: str) -> str:
    """Lowercase, collapse to a compact id-safe token."""
    t = text.strip().lower()
    t = re.sub(r"[^a-z0-9]+", "-", t)
    return t.strip("-")


def _c13_region(x: float) -> str:
    if x < 0:      return "shielded (<0)"
    if x < 40:     return "aliphatic (0-40)"
    if x < 70:     return "heteroatom-aliphatic (40-70)"
    if x < 100:    return "oxygenated/alkyne (70-100)"
    if x < 150:    return "aromatic/alkene (100-150)"
    if x < 190:    return "carbonyl acid/ester/amide (150-190)"
    if x < 230:    return "carbonyl ketone/aldehyde (190-230)"
    return "deshielded (>230)"


def _h1_region(x: float) -> str:
    if x < 0:      return "shielded (<0)"
    if x < 1.5:    return "alkyl (0-1.5)"
    if x < 3.0:    return "allylic/alpha-carbonyl (1.5-3)"
    if x < 4.5:    return "heteroatom-CH (3-4.5)"
    if x < 6.5:    return "vinyl/alkene (4.5-6.5)"
    if x < 8.5:    return "aromatic (6.5-8.5)"
    if x < 12.0:   return "aldehyde/heteroaromatic (8.5-12)"
    return "carboxylic-acid/H-bonded (>12)"


def _generic_region(x: float, width: float = 50.0) -> str:
    lo = int((x // width) * width)
    hi = lo + int(width)
    return f"{lo} to {hi} ppm"


def _region(nuc: str, x: float) -> str:
    if nuc == "13C":
        return _c13_region(x)
    if nuc == "1H":
        return _h1_region(x)
    return _generic_region(x)


_SHIFT_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)")


def _parse_shifts(block: str):
    """Yield float shift values from a 'a;b;c|a;b;c|...' spectrum string."""
    for entry in block.split("|"):
        entry = entry.strip()
        if not entry:
            continue
        m = _SHIFT_RE.match(entry)
        if m:
            try:
                yield float(m.group(1))
            except ValueError:
                continue


_SOLV_RE = re.compile(r"(\d+):(.*?)(?=\s+\d+:|$)")


def _parse_solvents(val: str) -> dict[str, str]:
    """'0:Chloroform-D1 (CDCl3) 1:Unreported' -> {'0':'Chloroform-D1 (CDCl3)'}"""
    out: dict[str, str] = {}
    for idx, name in _SOLV_RE.findall(val):
        name = name.strip()
        if name and name.lower() not in ("unreported", "unknown", "none"):
            out[idx] = name
    return out


_INCHI_FORMULA_RE = re.compile(r"InChI=1S?/([^/\s]+)")


def _formula_from_inchi(inchi: str) -> str:
    m = _INCHI_FORMULA_RE.search(inchi)
    if not m:
        return ""
    f = m.group(1)
    # reject if it looks like a layer marker rather than a formula
    if not re.match(r"^[A-Za-z0-9.]+$", f):
        return ""
    return f


def _iter_records(path: str):
    """Yield {tag: value} property dicts, one per SDF record."""
    props: dict[str, str] = {}
    cur_tag = None
    cur_val: list[str] = []
    with open(path, "r", errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if line.startswith("$$$$"):
                if cur_tag is not None:
                    props[cur_tag] = "\n".join(cur_val).strip()
                if props:
                    yield props
                props, cur_tag, cur_val = {}, None, []
                continue
            m = re.match(r">\s*<(.+?)>", line)
            if m:
                if cur_tag is not None:
                    props[cur_tag] = "\n".join(cur_val).strip()
                cur_tag = m.group(1)
                cur_val = []
            elif cur_tag is not None:
                cur_val.append(line)
    if cur_tag is not None:
        props[cur_tag] = "\n".join(cur_val).strip()
    if props:
        yield props


# ---------------------------------------------------------------------------
# Harvest
# ---------------------------------------------------------------------------
def harvest_nmrshiftdb() -> None:
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(PROC, exist_ok=True)

    if not os.path.exists(_SDF) or os.path.getsize(_SDF) < 1_000_000:
        raise FileNotFoundError(
            f"Raw SDF missing at {_SDF}. Download once with:\n"
            f'  curl -sL "{_SDF_URL}" -o "{_SDF}"'
        )

    # Aggregate per molecule (keyed by InChIKey, else record id) --------------
    # mol_key -> dict(text, formula, solvents:set, regions:set[(nuc,region)], prov)
    mols: dict[str, dict] = {}
    n_rec = n_spec = 0

    for props in _iter_records(_SDF):
        rec_id = props.get("nmrshiftdb2 ID", "").strip()
        # nmrshiftdb2 SDF spells the tags "INChI key" / "INChI" (capital N)
        inchikey = (props.get("INChI key") or props.get("InChI key") or "").strip()
        inchi = (props.get("INChI") or props.get("InChI") or "").strip()
        if inchikey.lower() in ("", "null", "none", "n/a", "na"):
            inchikey = ""
        n_rec += 1

        if inchikey:
            mol_key = inchikey.upper()
            mol_text = inchikey
        elif rec_id:
            mol_key = f"REC{rec_id}"
            mol_text = f"nmrshiftdb2 record {rec_id}"
        else:
            continue

        m = mols.setdefault(mol_key, dict(
            text=mol_text, formula="", solvents=set(), regions=set(),
            prov=f"nmrshiftdb#{rec_id}" if rec_id else "nmrshiftdb#na",
        ))
        if not m["formula"]:
            m["formula"] = _formula_from_inchi(inchi)

        solv_map = _parse_solvents(props.get("Solvent", ""))

        for tag, val in props.items():
            sm = re.match(r"Spectrum\s+(\S+)\s+(\d+)$", tag)
            if not sm:
                continue
            nuc, s_idx = sm.group(1), sm.group(2)
            if nuc == "H":
                nuc = "1H"
            if nuc not in _NUCLEI:
                continue
            n_spec += 1
            # solvent for this spectrum index
            solv = solv_map.get(s_idx)
            if solv:
                m["solvents"].add(solv)
            # shift regions
            for x in _parse_shifts(val):
                m["regions"].add((nuc, _region(nuc, x)))

    # Representative subset: sample molecules to hit the target band ----------
    keys = sorted(mols.keys())
    rng = random.Random(SEED)
    rng.shuffle(keys)

    rows: list[dict] = []
    ent: dict[str, tuple[str, str]] = {}   # id -> (text, type)
    rels: dict[str, str] = {}

    def add_ent(eid, text, etype):
        if eid not in ent:
            ent[eid] = (text, etype)

    def add_rel(rid, rtext):
        rels.setdefault(rid, rtext)

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        add_rel(rid, rtxt)
        rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=h_txt, relation_text=rtxt, tail_text=t_txt,
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov, year="", doi="",
        ))

    n_mol_used = 0
    for k in keys:
        if len(rows) >= TARGET_TRIPLES:
            break
        m = mols[k]
        # skip molecules that carry no attribute at all
        if not (m["solvents"] or m["regions"] or m["formula"]):
            continue
        n_mol_used += 1
        h_id = f"mol:{_slug(m['text'])}"
        h_txt = m["text"]
        prov = m["prov"]

        if m["formula"]:
            f_id = f"formula:{_slug(m['formula'])}"
            emit(h_id, h_txt, "Molecule",
                 "has_molecular_formula", "has molecular formula",
                 f_id, m["formula"], "Formula", prov)

        for solv in sorted(m["solvents"]):
            s_id = f"solvent:{_slug(solv)}"
            emit(h_id, h_txt, "Molecule",
                 "measured_in_solvent", "measured in solvent",
                 s_id, solv, "Solvent", prov)

        for nuc, region in sorted(m["regions"]):
            rid = f"has_{nuc.lower()}_shift"
            rtxt = f"has {nuc} shift"
            r_id = f"shift:{nuc.lower()}_{_slug(region)}"
            r_txt = f"{nuc} {region}"
            emit(h_id, h_txt, "Molecule", rid, rtxt,
                 r_id, r_txt, "ShiftRegion", prov)

    # -- write ----------------------------------------------------------------
    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain",
        "provenance", "year", "doi",
    ])
    assert len(df) > 0, "no triples built"
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)

    ent_df = pd.DataFrame(
        [(eid, t[0], t[1]) for eid, t in ent.items()],
        columns=["id", "text", "type"],
    ).sort_values("id")
    ent_df.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)

    rel_df = pd.DataFrame(
        sorted(rels.items()), columns=["relation_id", "relation_text"],
    )
    rel_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # -- report ---------------------------------------------------------------
    print(f"[nmrshiftdb] records scanned={n_rec} spectra={n_spec}")
    print(f"  molecules aggregated={len(mols)} used={n_mol_used}")
    print(f"  triples={len(df)} entities={len(ent_df)} relations={len(rel_df)}")
    print("  relation counts:")
    print(df["relation_id"].value_counts().to_string())
    print("  entity types:")
    print(ent_df["type"].value_counts().to_string())


if __name__ == "__main__":
    harvest_nmrshiftdb()
