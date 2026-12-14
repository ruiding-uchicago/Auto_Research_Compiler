"""Guide to PHARMACOLOGY (GtoPdb) -> KG (SHARE-ALIKE / SA layer).
Ligand-target interactions with binding affinities (pKi/pIC50/pKd/pEC50).

Source: https://www.guidetopharmacology.org/download.jsp
  DATA/interactions.csv, DATA/ligands.csv, DATA/targets_and_families.csv  (Version 2026.2, 2026-06-15)
License: content CC-BY-SA-4.0 + database ODbL -> BOTH share-alike/viral -> SEPARATE LAYER.

Download (already fetched into data/raw/gtopdb/):
  for f in targets_and_families.csv ligands.csv interactions.csv; do
    curl -sL -o data/raw/gtopdb/$f https://www.guidetopharmacology.org/DATA/$f
  done

Schema (7 relations):
  ligand      --targets_protein--> target           (from interactions)
  interaction --of_ligand-------->  ligand           (reified measurement node)
  interaction --on_target-------->  target
  interaction --has_affinity_bin-> bin:affinity_qN   (median affinity, QUARTILE bins)
  interaction --of_affinity_type-> class:affinitytype/<pki|pic50|...>
  ligand      --has_type--------->  class:ligandtype/<...>
  target      --in_family-------->  class:family/<family_id>

IDs: ligand:<gtp_id>, target:<uniprot> (else target:gtp<gtp_id>), class:*, bin:*.
target:<uniprot> bridges pdb / bindingdb / go.
Affinity binning: quartiles over the pooled median pAffinity distribution (all -log10(M) units).
"""
import os, re, math, hashlib
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
import numpy as np, pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(DATA_ROOT, "raw/gtopdb")
OUT = os.path.join(DATA_ROOT, "processed/gtopdb")
os.makedirs(OUT, exist_ok=True)

PAFF_UNITS = {"pIC50", "pKi", "pEC50", "pKd", "pKB", "pA2"}


def norm(s):
    s = re.sub(r"\s+", "_", str(s).strip().lower())
    s = re.sub(r"[^a-z0-9_./-]", "", s)
    return s.strip("_") or "na"


def numf(x):
    try:
        x = str(x).strip()
        return float(x) if x not in ("", "nan", "-", "None") else None
    except Exception:
        return None


# ---- load ----
tg = pd.read_csv(os.path.join(RAW, "targets_and_families.csv"), skiprows=1, dtype=str, low_memory=False)
lg = pd.read_csv(os.path.join(RAW, "ligands.csv"), skiprows=1, dtype=str, low_memory=False)
inx = pd.read_csv(os.path.join(RAW, "interactions.csv"), skiprows=1, dtype=str, low_memory=False)
print(f"loaded targets={len(tg)} ligands={len(lg)} interactions={len(inx)}")

# ---- resolve a canonical target id per GtP target id (prefer clean human uniprot) ----
tgt_uniprot, tgt_name, tgt_fams = {}, {}, {}
for _, r in tg.iterrows():
    tid = str(r["Target id"]).strip()
    if not tid or tid == "nan":
        continue
    up = str(r.get("Human SwissProt", "") or "").strip()
    if up and "|" not in up and " " not in up and up != "nan" and tid not in tgt_uniprot:
        tgt_uniprot[tid] = up
    tgt_name.setdefault(tid, str(r.get("Target name", "") or "").strip())
    fid = str(r.get("Family id", "") or "").strip()
    fname = str(r.get("Family name", "") or "").strip()
    if fid and fid != "nan":
        tgt_fams.setdefault(tid, {})[fid] = fname

# supplement uniprot / name from interactions when families file lacked it
for _, r in inx.iterrows():
    tid = str(r["Target ID"]).strip()
    if tid and tid != "nan":
        tgt_name.setdefault(tid, str(r.get("Target", "") or "").strip())
        if tid not in tgt_uniprot:
            up = str(r.get("Target UniProt ID", "") or "").strip()
            if up and "|" not in up and " " not in up and up not in ("", "nan", "-"):
                tgt_uniprot[tid] = up


def target_id(tid):
    up = tgt_uniprot.get(tid)
    return ("target:" + up) if up else ("target:gtp" + tid)


# ---- ligand type / name ----
lig_type = {str(r["Ligand ID"]).strip(): str(r["Type"] or "").strip() for _, r in lg.iterrows()}
lig_name = {str(r["Ligand ID"]).strip(): str(r["Name"] or "").strip() for _, r in lg.iterrows()}

# ---- quartile edges over pooled median pAffinity ----
meds = []
for _, r in inx.iterrows():
    if str(r.get("Affinity Units", "")).strip() in PAFF_UNITS:
        v = numf(r.get("Affinity Median"))
        if v is not None:
            meds.append(v)
edges = np.quantile(meds, [.25, .5, .75])
print(f"pAffinity medians n={len(meds)} quartile edges={edges.round(3).tolist()}")


def qbin(v):
    for i, e in enumerate(edges):
        if v < e:
            return i + 1
    return 4


QTEXT = {
    1: f"pAffinity Q1 (< {edges[0]:.2f})",
    2: f"pAffinity Q2 ({edges[0]:.2f}-{edges[1]:.2f})",
    3: f"pAffinity Q3 ({edges[1]:.2f}-{edges[2]:.2f})",
    4: f"pAffinity Q4 (>= {edges[2]:.2f})",
}

# ---- emit triples ----
rows = []


def add(h, rel, t, ht, rt, tt, hty, tty, prov):
    rows.append(dict(head_id=h, relation_id=rel, tail_id=t, head_text=ht, relation_text=rt,
                     tail_text=tt, head_type=hty, tail_type=tty, source_domain="gtopdb",
                     provenance=prov, year=None, doi=""))


seen_lt, seen_htype, seen_fam, seen_atype = set(), set(), set(), set()

for idx, r in inx.iterrows():
    lid = str(r["Ligand ID"]).strip()
    tid = str(r["Target ID"]).strip()
    if not lid or lid == "nan" or not tid or tid == "nan":
        continue
    lg_id = "ligand:" + lid
    tg_id = target_id(tid)
    lname = lig_name.get(lid) or str(r.get("Ligand", "") or "").strip() or lid
    tname = tgt_name.get(tid) or str(r.get("Target", "") or "").strip() or tid
    prov = f"gtopdb#interaction:{idx}"

    # ligand -> target (dedup per pair)
    if (lg_id, tg_id) not in seen_lt:
        add(lg_id, "targets_protein", tg_id, lname, "targets protein", tname,
            "Ligand", "Target", prov)
        seen_lt.add((lg_id, tg_id))

    # ligand has_type (dedup per ligand)
    lt = lig_type.get(lid) or str(r.get("Ligand Type", "") or "").strip()
    if lt and lt.lower() != "nan" and lid not in seen_htype:
        cid = "class:ligandtype/" + norm(lt)
        add(lg_id, "has_type", cid, lname, "has type", lt, "Ligand", "Class", prov)
        seen_htype.add(lid)

    # reified interaction with affinity (only when a numeric median pAffinity exists)
    units = str(r.get("Affinity Units", "")).strip()
    med = numf(r.get("Affinity Median"))
    if units in PAFF_UNITS and med is not None:
        iid = "interaction:" + hashlib.blake2b(
            f"{lid}|{tid}|{units}|{med}|{idx}".encode(), digest_size=8).hexdigest()
        itxt = f"{lname} on {tname}"
        add(iid, "of_ligand", lg_id, itxt, "of ligand", lname, "Interaction", "Ligand", prov)
        add(iid, "on_target", tg_id, itxt, "on target", tname, "Interaction", "Target", prov)
        q = qbin(med)
        add(iid, "has_affinity_bin", f"bin:affinity_q{q}", itxt, "has affinity bin",
            QTEXT[q], "Interaction", "Bin", prov)
        add(iid, "of_affinity_type", "class:affinitytype/" + norm(units), itxt,
            "of affinity type", units, "Interaction", "Class", prov)

# ---- target in_family (dedup per (target, family)) ----
for tid, fams in tgt_fams.items():
    tg_id = target_id(tid)
    tname = tgt_name.get(tid) or tid
    for fid, fname in fams.items():
        key = (tg_id, fid)
        if key in seen_fam:
            continue
        add(tg_id, "in_family", "class:family/" + fid, tname, "in family",
            fname or ("family " + fid), "Target", "Class", f"gtopdb#family:{fid}")
        seen_fam.add(key)

t = pd.DataFrame(rows, columns=["head_id", "relation_id", "tail_id", "head_text", "relation_text",
                                "tail_text", "head_type", "tail_type", "source_domain",
                                "provenance", "year", "doi"])
# drop any fully-identical rows defensively
t = t.drop_duplicates().reset_index(drop=True)
assert len(t) <= 2_000_000, f"exceeds cap: {len(t)}"
t.to_parquet(os.path.join(OUT, "triples.parquet"), index=False)

# ---- side files ----
ent = {}
for _, r in t.iterrows():
    ent[r.head_id] = (r.head_text, r.head_type)
    ent[r.tail_id] = (r.tail_text, r.tail_type)
pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
             columns=["id", "text", "type"]).to_csv(os.path.join(OUT, "entities.tsv"),
                                                     sep="\t", index=False)
t[["relation_id", "relation_text"]].drop_duplicates().to_csv(
    os.path.join(OUT, "relations.tsv"), sep="\t", index=False)

print(f"triples={len(t):,} entities={len(ent):,} relations={t.relation_id.nunique()}")
print(t.relation_id.value_counts().to_string())
