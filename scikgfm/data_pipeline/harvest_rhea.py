"""Phase 0 — rhea harvest (expert-curated biochemical REACTION knowledge graph).

Source
------
Rhea, the SIB/EBI expert-curated knowledge base of biochemical reactions
(https://www.rhea-db.org).  Release 141 (2026-06-10), read from the Expasy FTP mirror
https://ftp.expasy.org/databases/rhea/ :

    txt/rhea-kegg.reaction.gz   reaction entries; EQUATION lists ChEBI participants
    tsv/rhea-relationships.tsv  reaction-to-reaction `is_a` hierarchy
    tsv/rhea2xrefs.tsv          EC / GO / KEGG / MetaCyc / EcoCyc / Reactome / MACiE xrefs
    tsv/rhea2uniprot_sprot.tsv  reaction -> UniProtKB/Swiss-Prot enzyme accessions
    tsv/rhea-chebi-smiles.tsv   ChEBI id -> SMILES
    tsv/chebiId_name.tsv        ChEBI id -> name

Primary citation: Bansal, P. et al. "Rhea, the reaction knowledgebase in 2022."
Nucleic Acids Res 50, D693-D700 (2022).  https://doi.org/10.1093/nar/gkab1016

License (verified, quoted verbatim from https://ftp.expasy.org/databases/rhea/LICENSE.txt)
------------------------------------------------------------------------------------------
    LICENSE

    We have chosen to apply the Creative Commons Attribution 4.0 International
    (CC BY 4.0) License (https://creativecommons.org/licenses/by/4.0/) to all
    copyrightable parts of the Rhea database.

    All files in the Rhea FTP directory may be copied and redistributed freely,
    without advance permission, provided that this copyright statement is reproduced
    with each copy.

CC-BY-4.0 -> redistribution of derived data permitted (harvest conventions §6).

Download
--------
    B=https://ftp.expasy.org/databases/rhea
    curl -L -o data/raw/rhea/rhea-kegg.reaction.gz  $B/txt/rhea-kegg.reaction.gz
    gunzip -k data/raw/rhea/rhea-kegg.reaction.gz
    for f in rhea-relationships.tsv rhea2xrefs.tsv rhea2uniprot_sprot.tsv \
             rhea-chebi-smiles.tsv chebiId_name.tsv; do
        curl -L -o data/raw/rhea/$f $B/tsv/$f
    done
    curl -L -o data/raw/rhea/LICENSE.txt $B/LICENSE.txt

DIRECTIONALITY — one node per MASTER reaction (analogue of harvest conventions §5)
---------------------------------------------------------------------------
Rhea stores every reaction FOUR times: an undirected master (`=`), left-to-right (`=>`),
right-to-left (`=>` reversed) and bidirectional (`<=>`).  Emitting all four would
quadruple the graph with near-duplicate content — exactly the fabricated redundancy §5
forbids.  We keep **only the 18,558 master entries** and orient `has_reactant` /
`has_product` by the master's own left/right sides, which is Rhea's LR convention.  All
tsv side files are joined on their `MASTER_ID` column so nothing is lost.

WHY THIS KG EXISTS: PROCESS AS A FIRST-CLASS RELATION
-----------------------------------------------------
The reaction is the node; chemistry, catalysis and hierarchy hang off it as verbs:

    rxn:rhea_10000 --has_reactant-->         mol:chebi_16459
    rxn:rhea_10000 --has_product-->          mol:chebi_31011
    rxn:rhea_10000 --catalyzed_by_ec-->      class:ec_3.5.1.50
    rxn:rhea_10000 --catalyzed_by_protein--> prot:p12345
    rxn:rhea_10000 --has_go_term-->          class:go_0050168
    rxn:rhea_10000 --is_a-->                 rxn:rhea_51736
    rxn:rhea_10000 --has_reaction_class-->   class:transport_reaction
    rxn:rhea_10000 --has_cross_reference-->  xref:kegg_reaction_r00001
    mol:chebi_16459 --contains_element-->    elem:n
    class:ec_3.5.1.50 --belongs_to_ec_class--> class:ec_class_3_hydrolase

No continuous quantities exist in Rhea's public tsv layer, so NO binning was required
and no measurement events were reified (the reaction node is already the process node).

Run
---
    python data_pipeline/harvest_rhea.py
"""
from __future__ import annotations

import os
import re

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "rhea")
PROC = os.path.join(DATA_ROOT, "processed", "rhea")
KG = "rhea"

RHEA_DOI = "10.1093/nar/gkab1016"
RELEASE_YEAR = ""     # Rhea entries carry no per-reaction publication year -> never fabricate

EC_TOP = {"1": "oxidoreductase", "2": "transferase", "3": "hydrolase", "4": "lyase",
          "5": "isomerase", "6": "ligase", "7": "translocase"}

_ELEM_RE = re.compile(r"(Cl|Br|Se|Si|Na|Mg|Ca|Fe|Zn|Cu|Mn|Mo|Co|Ni|As|[BCNOPSFIKHV])")


def _slug(text) -> str:
    t = str(text).strip().lower()
    t = re.sub(r"\s+", "_", t)
    t = re.sub(r"[^a-z0-9._+()/\-]", "", t)
    return t.strip("_")


def _chebi_id(raw: str) -> str:
    return "mol:chebi_" + raw.strip().replace("CHEBI:", "").strip()


def _elements_from_smiles(smiles: str) -> list[str]:
    """Element symbols occurring in a SMILES string (aromatic lowercase folded up)."""
    if not smiles:
        return []
    s = re.sub(r"\[[0-9]+", "[", smiles)          # drop isotope numbers
    s = re.sub(r"(?<=[a-zA-Z])[0-9]+", "", s)     # drop ring-closure digits
    out, seen = [], set()
    for tok in _ELEM_RE.findall(s):
        if tok not in seen:
            seen.add(tok)
            out.append(tok)
    # aromatic lowercase atoms
    for tok in re.findall(r"(?<![A-Za-z])[cnops](?![a-z])", smiles):
        u = tok.upper()
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


# ---------------------------------------------------------------------------
def _parse_kegg_master(path: str) -> list[dict]:
    """Master (undirected, `=`) entries only: id, left ChEBIs, right ChEBIs, definition."""
    out, cur = [], None
    with open(path, errors="replace") as fh:
        for line in fh:
            if line.startswith("ENTRY"):
                cur = {"id": line.split("RHEA:")[-1].strip(), "eq": "", "def": ""}
            elif cur is None:
                continue
            elif line.startswith("DEFINITION"):
                cur["def"] = line[len("DEFINITION"):].strip()
            elif line.startswith("EQUATION"):
                cur["eq"] = line[len("EQUATION"):].strip()
            elif line.startswith("///"):
                eq = cur["eq"]
                # master reactions use a bare '='; directional children use '=>' / '<=>'
                if eq and "=>" not in eq and "<=" not in eq and " = " in eq:
                    left, right = eq.split(" = ", 1)
                    cur["left"] = re.findall(r"CHEBI:\d+", left)
                    cur["right"] = re.findall(r"CHEBI:\d+", right)
                    if cur["left"] and cur["right"]:
                        out.append(cur)
                cur = None
    return out


def build() -> dict:
    reactions = _parse_kegg_master(os.path.join(RAW, "rhea-kegg.reaction"))

    names = {}
    with open(os.path.join(RAW, "chebiId_name.tsv"), errors="replace") as fh:
        for line in fh:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 2:
                names[p[0].strip()] = p[1].strip()

    # chebiId_name.tsv covers ~91% of the participants.  For the rest, recover the label
    # from the entry's own DEFINITION line, which lists participant NAMES in exactly the
    # same order as EQUATION lists their CHEBI ids.  Only used when the two sides
    # tokenize to the same length (otherwise we leave the bare id).
    n_recovered = 0
    for rec in reactions:
        eq_ids = re.findall(r"CHEBI:\d+", rec["eq"])
        def_toks = [t.strip() for t in re.split(r"\s\+\s|\s=\s", rec["def"]) if t.strip()]
        if len(eq_ids) != len(def_toks):
            continue
        for ch, tok in zip(eq_ids, def_toks):
            if ch not in names:
                tok = re.sub(r"^\d+\s+", "", tok)          # strip stoichiometric coefficient
                if tok and not tok.startswith("CHEBI"):
                    names[ch] = tok
                    n_recovered += 1

    smiles = {}
    with open(os.path.join(RAW, "rhea-chebi-smiles.tsv"), errors="replace") as fh:
        for line in fh:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 2:
                smiles[p[0].strip()] = p[1].strip()

    xrefs = pd.read_csv(os.path.join(RAW, "rhea2xrefs.tsv"), sep="\t", dtype=str)
    rels = pd.read_csv(os.path.join(RAW, "rhea-relationships.tsv"), sep="\t", dtype=str)
    prot = pd.read_csv(os.path.join(RAW, "rhea2uniprot_sprot.tsv"), sep="\t", dtype=str)

    rows: list[dict] = []
    seen: set[tuple] = set()
    master_ids = {r["id"] for r in reactions}

    def add(h, r, t, ht, rt, tt, hty, tty, prov):
        if h == t:
            return
        k = (h, r, t)
        if k in seen:
            return
        seen.add(k)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty, tail_type=tty,
                         source_domain=KG, provenance=prov, year=RELEASE_YEAR,
                         doi=RHEA_DOI))

    def rxn_txt(rid, defn):
        return defn or f"RHEA:{rid}"

    # ---- 1. reaction participants ---------------------------------------
    mol_seen: set[str] = set()
    n_transport = 0
    for rec in reactions:
        rid = rec["id"]
        nid = f"rxn:rhea_{rid}"
        ntxt = rxn_txt(rid, rec["def"])
        prov = f"rhea#RHEA:{rid}"
        for side, rel, reltxt in ((rec["left"], "has_reactant", "has reactant"),
                                  (rec["right"], "has_product", "has product")):
            for ch in side:
                mid = _chebi_id(ch)
                mtxt = names.get(ch, ch)
                add(nid, rel, mid, ntxt, reltxt, mtxt, "Reaction", "Molecule", prov)
                mol_seen.add(ch)
        if set(rec["left"]) == set(rec["right"]):
            # same species on both sides = a transport / translocation reaction
            n_transport += 1
            add(nid, "has_reaction_class", "class:transport_reaction", ntxt,
                "has reaction class", "transport reaction", "Reaction", "Class", prov)
        else:
            add(nid, "has_reaction_class", "class:chemical_transformation", ntxt,
                "has reaction class", "chemical transformation", "Reaction", "Class", prov)

    # ---- 2. molecule chemistry -------------------------------------------
    n_mol_elem = 0
    for ch in sorted(mol_seen):
        smi = smiles.get(ch)
        if not smi:
            continue
        mid, mtxt = _chebi_id(ch), names.get(ch, ch)
        for el in _elements_from_smiles(smi):
            add(mid, "contains_element", f"elem:{el.lower()}", mtxt, "contains element",
                el, "Molecule", "Element", f"rhea#chebi-smiles:{ch}")
            n_mol_elem += 1

    # ---- 3. reaction hierarchy -------------------------------------------
    for f, ty, t in rels[["FROM_REACTION_ID", "TYPE", "TO_REACTION_ID"]].itertuples(index=False):
        if f in master_ids and t in master_ids and ty == "is_a":
            add(f"rxn:rhea_{f}", "is_a", f"rxn:rhea_{t}", f"RHEA:{f}", "is a",
                f"RHEA:{t}", "Reaction", "Reaction", f"rhea#relationship:{f}-{t}")

    # ---- 4. cross-references: EC / GO / external DBs ----------------------
    n_ec = n_go = n_xref = 0
    ec_seen: set[str] = set()
    for mid_, ident, db in xrefs[["MASTER_ID", "ID", "DB"]].itertuples(index=False):
        if mid_ not in master_ids or not isinstance(ident, str):
            continue
        nid = f"rxn:rhea_{mid_}"
        ntxt = f"RHEA:{mid_}"
        prov = f"rhea#xref:{mid_}:{db}"
        if db == "EC":
            eid = f"class:ec_{ident}"
            add(nid, "catalyzed_by_ec", eid, ntxt, "catalyzed by ec", f"EC {ident}",
                "Reaction", "EnzymeClass", prov)
            n_ec += 1
            ec_seen.add(ident)
        elif db == "GO":
            add(nid, "has_go_term", f"class:go_{_slug(ident.replace('GO:', ''))}", ntxt,
                "has go term", ident, "Reaction", "GoTerm", prov)
            n_go += 1
        else:
            add(nid, "has_cross_reference", f"xref:{_slug(db)}_{_slug(ident)}", ntxt,
                "has cross reference", f"{db} {ident}", "Reaction", "Identifier", prov)
            n_xref += 1

    # ---- 5. EC hierarchy --------------------------------------------------
    for ident in sorted(ec_seen):
        top = ident.split(".")[0]
        if top in EC_TOP:
            add(f"class:ec_{ident}", "belongs_to_ec_class",
                f"class:ec_class_{top}_{EC_TOP[top]}", f"EC {ident}",
                "belongs to ec class", EC_TOP[top].capitalize() + "s",
                "EnzymeClass", "EnzymeClass", f"rhea#ec:{ident}")

    # ---- 6. enzymes (UniProtKB/Swiss-Prot) --------------------------------
    n_prot = 0
    for mid_, acc in prot[["MASTER_ID", "ID"]].itertuples(index=False):
        if mid_ in master_ids and isinstance(acc, str) and acc:
            add(f"rxn:rhea_{mid_}", "catalyzed_by_protein", f"prot:{acc.lower()}",
                f"RHEA:{mid_}", "catalyzed by protein", acc, "Reaction", "Protein",
                f"rhea#uniprot:{mid_}:{acc}")
            n_prot += 1

    # -----------------------------------------------------------------------
    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
        "head_type", "tail_type", "source_domain", "provenance", "year", "doi"])
    df = df.drop(columns=["year"])   # Rhea has no per-reaction year -> do not fabricate

    ent: dict[str, tuple[str, str]] = {}
    for c in ("head", "tail"):
        for i_, t_, ty_ in zip(df[f"{c}_id"], df[f"{c}_text"], df[f"{c}_type"]):
            ent.setdefault(i_, (t_, ty_))
    ent_df = (pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                           columns=["id", "text", "type"]).sort_values("id"))
    rel_df = (df[["relation_id", "relation_text"]].drop_duplicates()
              .sort_values("relation_id"))

    os.makedirs(PROC, exist_ok=True)
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ent_df.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rel_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    stats = dict(n_master_reactions=len(reactions), n_transport=n_transport,
                 n_names_recovered_from_definition=n_recovered,
                 n_molecules=len(mol_seen), n_ec_edges=n_ec, n_go_edges=n_go,
                 n_xref_edges=n_xref, n_protein_edges=n_prot,
                 n_triples=len(df), n_entities=len(ent_df), n_relations=len(rel_df))
    print("[build]", stats)
    print("[build] entity types:", ent_df["type"].value_counts().to_dict())
    print("[build] relations:", rel_df.relation_id.tolist())
    return stats


if __name__ == "__main__":
    build()
