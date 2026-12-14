r"""DrugCentral -> KG (ShareAlike layer). Approved-drug compendium: drug->target,
drug->mechanism-of-action, drug->indication.

Source: https://drugcentral.org/download
  - drug.target.interaction.tsv.gz  (2021_09_01)  -> has_target (UniProt) + has_moa_action (ACTION_TYPE)
  - drugcentral.dump.11012023.sql.gz             -> omop_relationship table -> has_indication (UMLS/SNOMED disease)
                                                  -> structures table       -> struct_id -> drug name

License: CC-BY-SA-4.0  (SHARE-ALIKE / viral)  -> ships as a SEPARATE layer.
  Verified live 2026-07-22 at https://drugcentral.org/privacy :
  "DrugCentral is available under Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)."

This is a purely CATEGORICAL KG (drug/target/disease/action nodes). No continuous values,
so no binning and no reified measurement events are needed. Fully deterministic; no subsampling
(< 40k triples, well under the 2M cap). No fabrication: every triple traces to a source record.

Reproduce:
  # 1. drug-target interactions (targets + mechanism of action)
  curl -L -o data/raw/drugcentral/drug.target.interaction.tsv.gz \
    https://unmtid-dbs.net/download/DrugCentral/2021_09_01/drug.target.interaction.tsv.gz
  # 2. omop_relationship (indications) + structures (drug names) streamed out of the 1.4GB pg dump
  #    (dump NOT committed -- exceeds the ~500MB raw cap; stream-extract the two COPY blocks):
  curl -s -L https://unmtid-dbs.net/download/drugcentral.dump.11012023.sql.gz | gunzip -c | awk '
    /^COPY public\.(omop_relationship|structures) \(/ {t=$0;sub(/^COPY public\./,"",t);sub(/ .*/,"",t);cap=t;next}
    cap!="" && /^\\\.$/ {cap="";next}
    cap!="" {print > (cap".copy.tsv")}'
  #    then keep only id+name from structures:
  awk -F'\t' 'NF>=10{print $4"\t"$10}' structures.copy.tsv > struct_names.tsv
"""
import os, re, gzip, csv
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(DATA_ROOT, "raw/drugcentral")
OUT = os.path.join(DATA_ROOT, "processed/drugcentral")
os.makedirs(OUT, exist_ok=True)

DTI = os.path.join(RAW, "drug.target.interaction.tsv.gz")
OMOP = os.path.join(RAW, "omop_relationship.copy.tsv")
NAMES = os.path.join(RAW, "struct_names.tsv")


def slug(s):
    s = str(s).strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return re.sub(r"(^-+|-+$)", "", s)


# ---- struct_id -> drug name / drug id ----------------------------------------
name_by_sid = {}
with open(NAMES, encoding="utf-8") as fh:
    for line in fh:
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 2:
            continue
        sid, nm = parts[0], parts[1]
        if nm and nm != "\\N":
            name_by_sid[sid] = nm


def drug_node(sid, fallback_name=None):
    """Return (drug_id, drug_text) for a DrugCentral struct_id."""
    nm = name_by_sid.get(str(sid)) or (fallback_name if fallback_name and fallback_name != "\\N" else None)
    if nm:
        return "drug:" + slug(nm), nm
    return "drug:struct-" + str(sid), "struct_id " + str(sid)


rows = []


def add(h, r, t, ht, rt, tt, hty, tty, prov):
    rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht, relation_text=rt,
                     tail_text=tt, head_type=hty, tail_type=tty,
                     source_domain="drugcentral", provenance=prov))


# ---- has_target  +  has_moa_action  (from drug.target.interaction) -----------
UNIPROT_RE = re.compile(r"^[A-Z][0-9][A-Z0-9]{3,8}$")  # UniProt accession: letter, digit, then 4-9 alnum
seen_target, seen_moa = set(), set()
with gzip.open(DTI, "rt", encoding="utf-8", errors="replace") as fh:
    rdr = csv.DictReader(fh, delimiter="\t", quotechar='"')
    for row in rdr:
        sid = (row.get("STRUCT_ID") or "").strip()
        if not sid:
            continue
        did, dtext = drug_node(sid, row.get("DRUG_NAME"))
        acc = (row.get("ACCESSION") or "").strip()
        # ACCESSION may be pipe-separated (multi-subunit target complex) -> one edge per UniProt
        for up in [a.strip() for a in acc.split("|") if a.strip()]:
            if not UNIPROT_RE.match(up):
                continue
            key = (did, up)
            if key not in seen_target:
                add(did, "has_target", "target:" + up, dtext, "has target", up,
                    "Drug", "Target", "drugcentral-dti")
                seen_target.add(key)
        # ACTION_TYPE = mechanism-of-action verb (agonist / inhibitor / ...) -> drug-level moa
        at = (row.get("ACTION_TYPE") or "").strip()
        if at:
            aid = "action:" + slug(at)
            key = (did, aid)
            if key not in seen_moa:
                add(did, "has_moa_action", aid, dtext, "has moa action", at.title(),
                    "Drug", "Action", "drugcentral-dti")
                seen_moa.add(key)

# ---- has_indication  (from omop_relationship, relationship_name='indication') -
# columns: id, struct_id, concept_id, relationship_name, concept_name, umls_cui,
#          snomed_full_name, cui_semantic_type, snomed_conceptid
seen_ind = set()
with open(OMOP, encoding="utf-8") as fh:
    for line in fh:
        c = line.rstrip("\n").split("\t")
        if len(c) < 9:
            continue
        oid, sid, _cid, rel, cname, umls, _snfull, _sem, snomed = c[:9]
        rel = rel.strip()
        if rel != "indication":
            continue
        umls, snomed = umls.strip(), snomed.strip()
        cname = cname.strip() if cname != "\\N" else ""
        if not cname:
            continue
        did, dtext = drug_node(sid)
        # disease id: prefer UMLS CUI, else SNOMED concept id, else name slug
        if umls and umls != "\\N":
            dis_id = "disease:" + umls.lower()
        elif snomed and snomed != "\\N":
            dis_id = "disease:snomed-" + snomed
        else:
            dis_id = "disease:" + slug(cname)
        key = (did, dis_id)
        if key in seen_ind:
            continue
        seen_ind.add(key)
        add(did, "has_indication", dis_id, dtext, "has indication", cname,
            "Drug", "Disease", "drugcentral-omop#" + oid)

t = pd.DataFrame(rows, columns=["head_id", "relation_id", "tail_id", "head_text", "relation_text",
                                "tail_text", "head_type", "tail_type", "source_domain", "provenance"])
t = t.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
assert len(t) <= 2_000_000, "exceeds cap"
t.to_parquet(os.path.join(OUT, "triples.parquet"), index=False)

# side files
ent = {}
for r in t.itertuples(index=False):
    ent[r.head_id] = (r.head_text, r.head_type)
    ent[r.tail_id] = (r.tail_text, r.tail_type)
pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()], columns=["id", "text", "type"]) \
    .to_csv(os.path.join(OUT, "entities.tsv"), sep="\t", index=False)
t[["relation_id", "relation_text"]].drop_duplicates() \
    .to_csv(os.path.join(OUT, "relations.tsv"), sep="\t", index=False)

print(f"triples={len(t)} entities={len(ent)} relations={t.relation_id.nunique()}")
print(t.relation_id.value_counts().to_string())
