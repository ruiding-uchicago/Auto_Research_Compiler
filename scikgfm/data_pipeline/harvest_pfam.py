"""Phase 0 — Pfam / InterPro protein domain & family harvest.

Source
------
Pfam-A (protein family/domain database) + InterPro (integrative protein
signature database), both distributed by EMBL-EBI.
    https://ftp.ebi.ac.uk/pub/databases/Pfam/
    https://ftp.ebi.ac.uk/pub/databases/interpro/

Files used (cached under data/raw/pfam/)
------------------------------------------
    Pfam-A.clans.tsv.gz     Pfam current_release; 5 cols per row:
                            PFxxxxx <tab> CLxxxx <tab> clan_id <tab> short_name <tab> description
                            (clan columns empty when the family is not in a clan)
        https://ftp.ebi.ac.uk/pub/databases/Pfam/current_release/Pfam-A.clans.tsv.gz
    pfam2go                 GO Consortium external2go mapping, Pfam entries -> GO terms.
        https://ftp.ebi.ac.uk/pub/databases/GO/goa/external2go/pfam2go
    entry.list              InterPro entry accession -> entry type -> entry name.
        https://ftp.ebi.ac.uk/pub/databases/interpro/current_release/entry.list
    interpro2go             InterPro entries -> GO terms (external2go mapping).
        https://ftp.ebi.ac.uk/pub/databases/interpro/current_release/interpro2go
    ParentChildTreeFile.txt InterPro parent/child hierarchy (indentation = depth).
        https://ftp.ebi.ac.uk/pub/databases/interpro/current_release/ParentChildTreeFile.txt

License (VERIFIED — quoted verbatim from Pfam current_release/relnotes.txt sec.12)
----------------------------------------------------------------------------------
    "This database is free; you can redistribute it and/or modify it as you wish,
     under the terms of the CC0 1.0 license, a 'no copyright' license: The Pfam
     consortium has dedicated the work to the public domain, waiving all rights to
     the work worldwide under copyright law ... You can copy, modify, distribute and
     perform the work, even for commercial purposes, all without asking permission."
    (https://ftp.ebi.ac.uk/pub/databases/Pfam/current_release/relnotes.txt)
InterPro (which now hosts Pfam) carries the same CC0 1.0 dedication.
Registry license string: ``CC0-1.0``. Redistribution of derived data permitted.
The pfam2go / interpro2go GO-name
strings originate from the Gene Ontology (CC-BY-4.0); only GO accessions (which
are facts, not copyrightable) are used to bridge, GO names are surface text.
Registry license string: ``CC0-1.0``. Redistribution of derived data permitted.

Schema — four relation types
----------------------------
    pfam:<PFxxxxx>     --in_clan-->            clan:<CLxxxx>        Pfam family in a clan
    pfam:<PFxxxxx>     --has_go_annotation-->  go:GO:<id>          Pfam family -> GO term
    interpro:<IPRxxx>  --has_go_annotation-->  go:GO:<id>          InterPro entry -> GO term
    interpro:<IPRxxx>  --is_a_parent-->        interpro:<IPRxxx>   InterPro hierarchy (parent -> child)
    interpro:<IPRxxx>  --has_type-->           class:entrytype/<s> InterPro entry type

Entity-ID conventions
---------------------
    Pfam families:   pfam:<PFxxxxx>       (original accession, e.g. pfam:PF00001)
    Pfam clans:      clan:<CLxxxx>        (original accession, e.g. clan:CL0192)
    InterPro entries:interpro:<IPRxxxxxx> (original accession)
    GO terms:        go:GO:<id>           EXACT go KG id format -> bridges the `go` KG
    Entry types:     class:entrytype/<slug>  (e.g. class:entrytype/domain)

The go:GO:* ids are byte-identical to those in data/processed/go so the two KGs
share GO-term nodes at load time (2573/2574 pfam2go and 5586/5590 interpro2go GO
accessions are present in the go KG at build time).

Note: the second CC0 sentence about GO names below stands — GO accessions (facts)
are used to bridge; GO name strings originate from the Gene Ontology (CC-BY-4.0)
and are carried only as surface text.

Binning / reification / trajectory
-----------------------------------
None applicable. Every relation here is categorical membership / typing / hierarchy;
there are no continuous measurements (harvest conventions section 3 & 4 n/a) and no
trajectory data (section 5 n/a).

Cap rule
--------
No subsampling: total ~130k triples, far under the 2,000,000-triple cap.

Run
---
    python data_pipeline/harvest_pfam.py
"""
from __future__ import annotations

import gzip
import os
import re
import subprocess

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "pfam")
PROC = os.path.join(DATA_ROOT, "processed", "pfam")
KG = "pfam"

TRIPLE_CAP = 2_000_000

COLS = [
    "head_id", "relation_id", "tail_id",
    "head_text", "relation_text", "tail_text",
    "head_type", "tail_type",
    "source_domain", "provenance",
]

SOURCES = {
    "Pfam-A.clans.tsv.gz":
        "https://ftp.ebi.ac.uk/pub/databases/Pfam/current_release/Pfam-A.clans.tsv.gz",
    "pfam2go":
        "https://ftp.ebi.ac.uk/pub/databases/GO/goa/external2go/pfam2go",
    "entry.list":
        "https://ftp.ebi.ac.uk/pub/databases/interpro/current_release/entry.list",
    "interpro2go":
        "https://ftp.ebi.ac.uk/pub/databases/interpro/current_release/interpro2go",
    "ParentChildTreeFile.txt":
        "https://ftp.ebi.ac.uk/pub/databases/interpro/current_release/ParentChildTreeFile.txt",
}

_WS = re.compile(r"\s+")
# "... > GO:<name> ; GO:<id>"  (pfam2go / interpro2go external2go format)
_X2GO = re.compile(r"> GO:(?P<name>.+?) ; (?P<goid>GO:\d+)\s*$")


def _clean(s: str) -> str:
    return _WS.sub(" ", s.strip())


def _ensure_inputs() -> None:
    os.makedirs(RAW, exist_ok=True)
    for name, url in SOURCES.items():
        path = os.path.join(RAW, name)
        if os.path.exists(path):
            print(f"[pfam] cached: {name}", flush=True)
            continue
        print(f"[pfam] downloading {url} ...", flush=True)
        tmp = path + ".part"
        rc = subprocess.run(
            ["curl", "-sSL", "--fail", "--max-time", "600", "-o", tmp, url],
            capture_output=True, text=True,
        )
        if rc.returncode != 0:
            raise RuntimeError(f"curl failed for {url}:\n{rc.stderr.strip()}")
        os.replace(tmp, path)
        print(f"[pfam] saved: {name} ({os.path.getsize(path):,} bytes)", flush=True)


def build() -> dict:
    _ensure_inputs()

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}

    def node(eid: str, text: str, etype: str) -> str:
        if eid not in ent_text:
            ent_text[eid] = _clean(text) if text else eid
            ent_type[eid] = etype
        elif text and (ent_text[eid] == eid):
            ent_text[eid] = _clean(text)
        return eid

    rows: list[tuple] = []

    # -------- 1. Pfam-A.clans.tsv : family names, clan names, in_clan edges --------
    fam_name: dict[str, str] = {}   # PFxxxxx -> readable text
    n_in_clan = 0
    with gzip.open(os.path.join(RAW, "Pfam-A.clans.tsv.gz"), "rt", encoding="utf-8") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 5:
                continue
            pf, clan_acc, clan_id, short, desc = (p.strip() for p in parts[:5])
            if not pf.startswith("PF"):
                continue
            # family text: description preferred, else short name
            fam_txt = desc or short or pf
            fam_name[pf] = fam_txt
            fam_id = node(f"pfam:{pf}", fam_txt, "Family")
            if clan_acc and clan_acc.startswith("CL"):
                clan_txt = clan_id or clan_acc
                clan_node = node(f"clan:{clan_acc}", clan_txt, "Clan")
                rows.append((
                    fam_id, "in_clan", clan_node,
                    ent_text[fam_id], "in clan", ent_text[clan_node],
                    "Family", "Clan",
                    KG, f"pfam_clans#{pf}",
                ))
                n_in_clan += 1
    print(f"[pfam] in_clan edges: {n_in_clan:,}  ({len(fam_name):,} Pfam families)", flush=True)

    # -------- 2. pfam2go : Pfam family -> GO term --------
    n_pfam2go = 0
    with open(os.path.join(RAW, "pfam2go"), encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("!"):
                continue
            # "Pfam:PF00001 7tm_1 > GO:<name> ; GO:0004930"
            head = line.split(">", 1)[0].strip()
            m = _X2GO.search(line)
            if not m or not head.startswith("Pfam:"):
                continue
            pf = head.split()[0].split(":", 1)[1].strip()
            go_id = m.group("goid")
            go_name = _clean(m.group("name"))
            fam_id = node(f"pfam:{pf}", fam_name.get(pf, pf), "Family")
            go_node = node(f"go:{go_id}", go_name, "GoTerm")
            rows.append((
                fam_id, "has_go_annotation", go_node,
                ent_text[fam_id], "has go annotation", ent_text[go_node],
                "Family", "GoTerm",
                KG, f"pfam2go#{pf}:{go_id}",
            ))
            n_pfam2go += 1
    print(f"[pfam] has_go_annotation (Pfam) edges: {n_pfam2go:,}", flush=True)

    # -------- 3. entry.list : InterPro entry names + types (has_type) --------
    ipr_name: dict[str, str] = {}
    type_display = {
        "active_site": "Active site", "binding_site": "Binding site",
        "conserved_site": "Conserved site", "domain": "Domain",
        "family": "Family", "homologous_superfamily": "Homologous superfamily",
        "ptm": "PTM", "repeat": "Repeat",
    }
    n_has_type = 0
    with open(os.path.join(RAW, "entry.list"), encoding="utf-8") as fh:
        header = True
        for line in fh:
            if header:
                header = False
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3:
                continue
            acc, etype, name = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if not acc.startswith("IPR"):
                continue
            ipr_name[acc] = name
            ipr_id = node(f"interpro:{acc}", name, "Entry")
            slug = etype.lower()
            class_id = node(f"class:entrytype/{slug}",
                            type_display.get(slug, etype.replace('_', ' ')), "Class")
            rows.append((
                ipr_id, "has_type", class_id,
                ent_text[ipr_id], "has type", ent_text[class_id],
                "Entry", "Class",
                KG, f"interpro_entry#{acc}",
            ))
            n_has_type += 1
    print(f"[pfam] has_type edges: {n_has_type:,}  ({len(ipr_name):,} InterPro entries)", flush=True)

    # -------- 4. interpro2go : InterPro entry -> GO term --------
    n_ipr2go = 0
    with open(os.path.join(RAW, "interpro2go"), encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("!"):
                continue
            head = line.split(">", 1)[0].strip()
            m = _X2GO.search(line)
            if not m or not head.startswith("InterPro:"):
                continue
            acc = head.split()[0].split(":", 1)[1].strip()
            go_id = m.group("goid")
            go_name = _clean(m.group("name"))
            ipr_id = node(f"interpro:{acc}", ipr_name.get(acc, acc), "Entry")
            go_node = node(f"go:{go_id}", go_name, "GoTerm")
            rows.append((
                ipr_id, "has_go_annotation", go_node,
                ent_text[ipr_id], "has go annotation", ent_text[go_node],
                "Entry", "GoTerm",
                KG, f"interpro2go#{acc}:{go_id}",
            ))
            n_ipr2go += 1
    print(f"[pfam] has_go_annotation (InterPro) edges: {n_ipr2go:,}", flush=True)

    # -------- 5. ParentChildTreeFile : InterPro hierarchy (parent -> child) --------
    # Each line: "--...--IPRxxxxxx::name::"  where the number of leading "--"
    # pairs is the depth. Parent = nearest ancestor at depth-1.
    n_parent = 0
    stack: list[str] = []  # stack[d] = IPR acc at depth d
    line_re = re.compile(r"^((?:--)*)(IPR\d+)::(.*?)::")
    with open(os.path.join(RAW, "ParentChildTreeFile.txt"), encoding="utf-8") as fh:
        for line in fh:
            m = line_re.match(line.rstrip("\n"))
            if not m:
                continue
            depth = len(m.group(1)) // 2
            acc = m.group(2)
            name = m.group(3).strip()
            ipr_name.setdefault(acc, name)
            node(f"interpro:{acc}", ipr_name.get(acc, name), "Entry")
            stack = stack[:depth]
            if depth > 0 and len(stack) == depth:
                parent_acc = stack[depth - 1]
                p_id = f"interpro:{parent_acc}"
                c_id = f"interpro:{acc}"
                rows.append((
                    p_id, "is_a_parent", c_id,
                    ent_text[p_id], "is a parent", ent_text[c_id],
                    "Entry", "Entry",
                    KG, f"interpro_tree#{parent_acc}>{acc}",
                ))
                n_parent += 1
            stack.append(acc)
    print(f"[pfam] is_a_parent edges: {n_parent:,}", flush=True)

    # -------- assemble --------
    df = pd.DataFrame(rows, columns=COLS)
    df = df[df["head_id"] != df["tail_id"]]
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    assert len(df) <= TRIPLE_CAP, f"{len(df):,} exceeds cap {TRIPLE_CAP:,}"
    for col in COLS:
        df[col] = df[col].astype("string")

    used_ids = pd.unique(pd.concat([df["head_id"], df["tail_id"]], ignore_index=True))
    entities_df = pd.DataFrame(
        [(eid, ent_text[eid], ent_type[eid]) for eid in sorted(used_ids)],
        columns=["id", "text", "type"],
    )
    relations_df = (
        df[["relation_id", "relation_text"]].drop_duplicates()
        .sort_values("relation_id").reset_index(drop=True)
    )

    os.makedirs(PROC, exist_ok=True)
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    entities_df.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    relations_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    n_triples, n_entities, n_relations = len(df), len(entities_df), len(relations_df)
    print(f"\n[pfam] {n_triples:,} triples | {n_entities:,} entities | {n_relations} relations",
          flush=True)
    print("  triples by relation:")
    for r, n in df["relation_id"].value_counts().items():
        print(f"    {r:20s} {n:>8,}  ({n / n_triples:5.1%})")
    print("  entities by type:")
    for t, n in entities_df["type"].value_counts().items():
        print(f"    {t:14s} {n:>8,}")
    return dict(n_triples=n_triples, n_entities=n_entities, n_relations=n_relations)


if __name__ == "__main__":
    build()
