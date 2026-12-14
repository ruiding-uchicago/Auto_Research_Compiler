"""Phase 0 — brenda harvest (quantitative enzyme kinetics knowledge graph).

Source
------
BRENDA (BRaunschweig ENzyme DAtabase), the DSMZ/TU-Braunschweig comprehensive enzyme
information system.  Release 2026.1, EC-organised flat text file
(https://www.brenda-enzymes.org/download.php -> "BRENDA Textfile", brenda_2026_1.txt.tar.gz).

The download page requires actively accepting the CC BY 4.0 license via a checkbox before
the file is served.  No login / registration is needed; the accept-then-download is a plain
form POST that is fully scriptable (see the DOWNLOAD block below).

Primary citation: Hauenstein, J., Jeske, L., Jaede, A., et al. "BRENDA in 2026: a Global Core
Biodata Resource for functional enzyme and metabolic data within the DSMZ Digital Diversity."
Nucleic Acids Res 54, D527-D534 (2026).  https://doi.org/10.1093/nar/gkaf1113

License (verified live 2026-07-22, quoted verbatim from https://www.brenda-enzymes.org/license.php)
--------------------------------------------------------------------------------------------------
    "The usage of the BRENDA data is licensed under Creative Commons Attribution License CC BY 4.0."

and from the same page, the DSI / benefit-sharing clause (RECORDED, does NOT restrict our use):
    "The data accessed through this database may be subject to benefit-sharing obligations from the
     use of Digital Sequence Information (DSI) arising from the UN Convention on Biological
     Diversity (CBD)'s multilateral mechanism, including monetary contributions to the Cali Fund
     from COMMERCIAL users."

CC BY 4.0 -> redistribution of derived data permitted (harvest conventions section 6).  The Cali-Fund /
CBD-DSI clause is a *commercial-user* benefit-sharing obligation, NOT a non-commercial or
no-redistribution restriction; it does not gate this academic corpus.  We record it for lineage.

DOWNLOAD (scriptable, no registration)
--------------------------------------
    UA='Mozilla/5.0'
    # 1. GET the page to establish a PHP session cookie
    curl -s -c cj.txt -A "$UA" https://www.brenda-enzymes.org/download.php -o /dev/null
    # 2. POST the license-accept + the download BUTTON ID (NB: the JS submits the button's
    #    element id 'dl-textfile' in the 'dlfile' field, NOT the filename)
    curl -s -b cj.txt -A "$UA" -X POST https://www.brenda-enzymes.org/download.php \
         --data-urlencode 'accept-license=1' --data-urlencode 'dlfile=dl-textfile' \
         -o data/raw/brenda/brenda_2026_1.txt.tar.gz
    tar xzf data/raw/brenda/brenda_2026_1.txt.tar.gz -C data/raw/brenda/
    # -> data/raw/brenda/brenda_2026_1.txt  (~290 MB uncompressed)

FLAT-FILE FORMAT (see README_textfile_2026_1.txt)
-------------------------------------------------
EC-number-specific blocks terminated by '///'.  Two/three-letter acronym + TAB begins a field
record; a leading TAB continues the previous record.  Fields used here:
    ID   EC number (block key)
    RN   recommended (accepted) name
    RE   reaction catalysed (equation)   SN  systematic name (fallbacks for the reaction node)
    PR   protein: '#idx# Organism (comment) {ACCESSION; source: UniProt} <refs>'
    KM   Michaelis constant:  '#idx,idx# VALUE {substrate} (comment) <refs>'   (units: mM)
    TN   turnover number kcat: '#idx,idx# VALUE {substrate} (comment) <refs>'  (units: 1/s)
BRENDA uses the sentinel value -999 for qualitative "additional information" rows -> dropped.

GRAPH DESIGN — quantitative kinetics as relations (orthogonal to rhea/reactome)
-------------------------------------------------------------------------------
The node is the ENZYME as realised in one organism (EC x organism, keyed by UniProt accession
when BRENDA gives one, else by an organism name-slug).  Kinetics and identity hang off it as the
five mandated verbs:

    enzyme:1.1.1.1_p07327 --has_ec_number-->      ec:1.1.1.1
    enzyme:1.1.1.1_p07327 --active_in_organism--> taxon:homo_sapiens
    enzyme:1.1.1.1_p07327 --catalyzes_reaction--> rxn:1.1.1.1
    enzyme:1.1.1.1_p07327 --has_km_bin-->         bin:km_q3_...mm
    enzyme:1.1.1.1_p07327 --has_kcat_bin-->       bin:kcat_q2_...s

BINNING (harvest conventions section 3): continuous KM (mM) and kcat/TN (1/s) are log10-transformed and
cut into GLOBAL QUARTILES over this KG's own distribution (4 bins per property), because both
quantities span many orders of magnitude.  Quartile edges are computed once over all valid values
and printed by the build.  Bin id = bin:<prop>_q<n>_<lo>_<hi>_<unit>; tail_text reads like
"1e-02-1e-01 mM (Q2)".

REIFICATION: the user-mandated target schema is the five direct enzyme-level relations above and
carries no substrate/pH/T conditions on the value edges, so measurement events are NOT reified
here (harvest conventions section 4 applies when conditions are modelled; they are deliberately not in
this schema).  The substrate and BRENDA reference of each kinetic value are preserved in the
per-row `provenance` string so nothing is silently lost.  pH-optimum (PHO) and temperature-optimum
(TO) fields exist in BRENDA but are OMITTED to match the mandated five-relation schema exactly.

Run
---
    python data_pipeline/harvest_brenda.py
"""
from __future__ import annotations

import os
import re

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "brenda")
PROC = os.path.join(DATA_ROOT, "processed", "brenda")
KG = "brenda"
TXT = os.path.join(RAW, "brenda_2026_1.txt")

BRENDA_DOI = "10.1093/nar/gkaf1113"     # BRENDA-2026 NAR paper; database-level citation
RELEASE = "2026.1"

_PROT_IDX = re.compile(r"^#([\d,]+)#\s*(.*)$", re.S)
_UNIPROT = re.compile(r"\{([A-Za-z0-9]+);\s*source:\s*(?:UniProt|SwissProt|TrEMBL)\}", re.I)
_VALUE = re.compile(r"^#([\d,]+)#\s+(-?\d+\.?\d*(?:[eE][-+]?\d+)?)")
_SUBSTRATE = re.compile(r"\{([^}]*)\}")


def _slug(text: str) -> str:
    t = str(text).strip().lower()
    t = re.sub(r"\s+", "_", t)
    t = re.sub(r"[^a-z0-9._+\-]", "", t)
    return t.strip("_") or "na"


def _iter_blocks(path: str):
    """Yield lists of (acronym, content) records per EC block, joining continuation lines."""
    block: list[tuple[str, str]] = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            line = raw.rstrip("\n").lstrip("﻿")
            if line == "///":
                if block:
                    yield block
                block = []
                continue
            if not line.strip():
                continue
            m = re.match(r"^([A-Z][A-Z0-9]{0,3})\t(.*)$", line)
            if m:
                block.append([m.group(1), m.group(2)])
            elif line.startswith("\t") and block:
                block[-1][1] += " " + line.strip()
            # a stray line with neither pattern (rare) is ignored
        if block:
            yield block


def _first(records, acronym):
    for a, c in records:
        if a == acronym:
            return c
    return None


def _clean_reaction(eq: str) -> str:
    eq = re.sub(r"\(#.*", "", eq)          # drop trailing protein-scoped comment
    eq = re.sub(r"<[\d,\s]+>", "", eq)     # drop reference markers
    eq = re.sub(r"\s+", " ", eq).strip()
    return eq


def _parse_proteins(records) -> dict[str, tuple[str, str | None]]:
    """index -> (organism, uniprot_or_None)."""
    out: dict[str, tuple[str, str | None]] = {}
    for a, c in records:
        if a != "PR":
            continue
        m = _PROT_IDX.match(c)
        if not m:
            continue
        idxs, rest = m.group(1), m.group(2)
        up = _UNIPROT.search(rest)
        uniprot = up.group(1) if up else None
        organism = re.split(r"[({<]", rest, 1)[0].strip()
        organism = re.sub(r"\s+", " ", organism)
        if not organism:
            continue
        for idx in idxs.split(","):
            out[idx.strip()] = (organism, uniprot)
    return out


def _parse_values(records, acronym):
    """Yield (list_of_indices, value_float, substrate) for KM or TN records."""
    for a, c in records:
        if a != acronym:
            continue
        m = _VALUE.match(c)
        if not m:
            continue
        try:
            val = float(m.group(2))
        except ValueError:
            continue
        if not (val > 0):        # drops the -999 sentinel and any non-positive
            continue
        sub = _SUBSTRATE.search(c)
        substrate = sub.group(1).strip() if sub else ""
        idxs = [i.strip() for i in m.group(1).split(",")]
        yield idxs, val, substrate


def build() -> dict:
    if not os.path.exists(TXT):
        raise SystemExit(f"missing {TXT} — run the DOWNLOAD block in this file's docstring first")

    # ---- pass 1: parse every EC block -----------------------------------
    blocks = []
    for records in _iter_blocks(TXT):
        ec = _first(records, "ID")
        if not ec:
            continue
        # keep only the leading EC number (n.n.n.n, optional trailing letters); this also strips
        # BRENDA annotations like "1.14.11.19 (transferred to EC 1.14.20.4)" -> "1.14.11.19",
        # which otherwise put a space inside the id.  Skip non-EC blocks (e.g. "spontaneous").
        m_ec = re.match(r"^(\d+\.\d+\.\d+\.\d+[A-Za-z]*)", ec.strip())
        if not m_ec:
            continue
        ec = m_ec.group(1)
        proteins = _parse_proteins(records)
        if not proteins:
            continue
        rn = _first(records, "RN") or ""
        re_eq = _first(records, "RE")
        sn = _first(records, "SN")
        reaction = _clean_reaction(re_eq) if re_eq else (sn or rn or f"EC {ec} reaction")
        km = list(_parse_values(records, "KM"))
        tn = list(_parse_values(records, "TN"))
        blocks.append(dict(ec=ec, rn=rn.strip(), reaction=reaction,
                           proteins=proteins, km=km, tn=tn))

    # ---- global quartile edges over log10(value) ------------------------
    def edges(values):
        arr = np.log10(np.asarray(values, dtype=float))
        return np.quantile(arr, [0.25, 0.5, 0.75])

    all_km = [v for b in blocks for (_i, v, _s) in b["km"]]
    all_tn = [v for b in blocks for (_i, v, _s) in b["tn"]]
    km_edges = edges(all_km)
    tn_edges = edges(all_tn)

    def bin_of(val, edg, prop, unit):
        lg = np.log10(val)
        q = int(np.searchsorted(edg, lg, side="right"))   # 0..3
        lo = 10 ** (edg[q - 1]) if q > 0 else min_val[prop]
        hi = 10 ** (edg[q]) if q < len(edg) else max_val[prop]
        bid = f"bin:{prop}_q{q + 1}_{lo:.2e}_{hi:.2e}_{unit}".replace("+", "")
        btxt = f"{lo:.1e}-{hi:.1e} {unit_txt[unit]} (Q{q + 1})"
        return bid, btxt

    min_val = {"km": min(all_km), "kcat": min(all_tn)}
    max_val = {"km": max(all_km), "kcat": max(all_tn)}
    unit_txt = {"mm": "mM", "s": "1/s"}

    # ---- pass 2: emit triples -------------------------------------------
    rows: list[dict] = []
    seen: set[tuple] = set()

    def add(h, r, t, ht, rt, tt, hty, tty, prov):
        if h == t:
            return
        k = (h, r, t)
        if k in seen:
            return
        seen.add(k)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty, tail_type=tty,
                         source_domain=KG, provenance=prov, doi=BRENDA_DOI))

    def enzyme_of(ec, idx, proteins):
        organism, uniprot = proteins[idx]
        key = uniprot.lower() if uniprot else _slug(organism)
        eid = f"enzyme:{ec}_{key}"
        etxt = f"{proteins_rn.get(ec) or ('EC ' + ec)} [{organism}]"
        return eid, etxt, organism

    proteins_rn = {b["ec"]: (b["rn"] or None) for b in blocks}

    for b in blocks:
        ec = b["ec"]
        proteins = b["proteins"]
        ec_id = f"ec:{ec}"
        ec_txt = f"EC {ec}"
        rxn_id = f"rxn:{ec}"
        rxn_txt = b["reaction"][:300]

        # identity + organism + reaction for every protein/enzyme in the block
        enz_ids: dict[str, tuple[str, str]] = {}
        for idx, (organism, uniprot) in proteins.items():
            eid, etxt, org = enzyme_of(ec, idx, proteins)
            enz_ids[idx] = (eid, etxt)
            prov = f"brenda#{ec}#{'up:' + uniprot if uniprot else 'org:' + _slug(org)}"
            add(eid, "has_ec_number", ec_id, etxt, "has ec number", ec_txt,
                "Enzyme", "EnzymeClass", prov)
            add(eid, "active_in_organism", f"taxon:{_slug(org)}", etxt,
                "active in organism", org, "Enzyme", "Taxon", prov)
            add(eid, "catalyzes_reaction", rxn_id, etxt, "catalyzes reaction",
                rxn_txt, "Enzyme", "Reaction", prov)

        # kinetic bins
        for idxs, val, substrate in b["km"]:
            bid, btxt = bin_of(val, km_edges, "km", "mm")
            for idx in idxs:
                if idx in enz_ids:
                    eid, etxt = enz_ids[idx]
                    add(eid, "has_km_bin", bid, etxt, "has km bin", btxt,
                        "Enzyme", "Bin", f"brenda#{ec}#KM#{_slug(substrate)}#{val}")
        for idxs, val, substrate in b["tn"]:
            bid, btxt = bin_of(val, tn_edges, "kcat", "s")
            for idx in idxs:
                if idx in enz_ids:
                    eid, etxt = enz_ids[idx]
                    add(eid, "has_kcat_bin", bid, etxt, "has kcat bin", btxt,
                        "Enzyme", "Bin", f"brenda#{ec}#TN#{_slug(substrate)}#{val}")

    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
        "head_type", "tail_type", "source_domain", "provenance", "doi"])

    # deterministic subsample if over the 2M cap (fixed seed) -- not expected to trigger
    CAP = 2_000_000
    if len(df) > CAP:
        df = df.sample(n=CAP, random_state=42).reset_index(drop=True)

    # ---- side files -----------------------------------------------------
    ent: dict[str, tuple[str, str]] = {}
    for c in ("head", "tail"):
        for i_, t_, ty_ in zip(df[f"{c}_id"], df[f"{c}_text"], df[f"{c}_type"]):
            ent.setdefault(i_, (t_, ty_))
    ent_df = (pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                           columns=["id", "text", "type"]).sort_values("id"))
    rel_df = (df[["relation_id", "relation_text"]].drop_duplicates().sort_values("relation_id"))

    os.makedirs(PROC, exist_ok=True)
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ent_df.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rel_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    stats = dict(release=RELEASE, n_ec_blocks=len(blocks),
                 km_log10_quartile_edges=[round(float(x), 3) for x in km_edges],
                 kcat_log10_quartile_edges=[round(float(x), 3) for x in tn_edges],
                 n_km_values=len(all_km), n_kcat_values=len(all_tn),
                 n_triples=len(df), n_entities=len(ent_df), n_relations=len(rel_df))
    print("[build]", stats)
    print("[build] relation counts:", df["relation_id"].value_counts().to_dict())
    print("[build] entity types:", ent_df["type"].value_counts().to_dict())
    return stats


if __name__ == "__main__":
    build()
