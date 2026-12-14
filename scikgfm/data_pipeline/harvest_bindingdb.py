"""BindingDB -> KG (SA layer). Measured protein-ligand binding affinities.
Source: bindingdb.org/bind/downloads (BindingDB_All TSV). License: CC-BY-SA-3.0 (SHARE-ALIKE)."""
import os, re, zipfile, hashlib, math, csv, pandas as pd, numpy as np
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
ZIP=os.path.join(DATA_ROOT, "raw/bindingdb/BindingDB_All_202607_tsv.zip")
OUT=os.path.join(DATA_ROOT, "processed/bindingdb"); os.makedirs(OUT,exist_ok=True)
QL=["very-low","low","high","very-high"]
COLS=["Ligand SMILES","Ki (nM)","IC50 (nM)","Kd (nM)","UniProt (SwissProt) Primary ID of Target Chain 1"]
def numf(x):
    try:
        x=str(x).strip().lstrip("><=~ ");  return float(x) if x not in ("","nan") else None
    except: return None
recs=[]  # (smiles, uniprot, atype, pAff)
zf=zipfile.ZipFile(ZIP); name=zf.namelist()[0]
with zf.open(name) as fh:
    for chunk in pd.read_csv(fh,sep="\t",usecols=lambda c:c in COLS,dtype=str,chunksize=300000,
                             quoting=csv.QUOTE_NONE,on_bad_lines="skip",engine="c"):
        chunk=chunk.rename(columns={"UniProt (SwissProt) Primary ID of Target Chain 1":"up","Ligand SMILES":"smi"})
        for r in chunk.itertuples(index=False):
            smi=getattr(r,"smi",None); up=getattr(r,"up",None)
            if not smi or not up or str(smi)=="nan" or str(up)=="nan" or " " in str(up): continue
            for col,at in [("Ki (nM)","ki"),("Kd (nM)","kd"),("IC50 (nM)","ic50")]:
                v=numf(getattr(r,col.replace(" ","_").replace("(","").replace(")","").replace("__","_"),None) if False else dict(zip(chunk.columns,r))[col]) if col in chunk.columns else None
                if v and v>0:
                    pAff=-math.log10(v*1e-9); recs.append((str(smi),str(up),at,pAff)); break
print("raw binding records:",len(recs))
df=pd.DataFrame(recs,columns=["smi","up","at","p"]).drop_duplicates(["smi","up","at"])
# deterministic subsample to keep triples <=2M (each binding -> ~4 triples + shared binds_target)
def keep(row): return int(hashlib.blake2b((row.smi+row.up+row.at).encode(),digest_size=8).hexdigest(),16)%1000
df["h"]=df.apply(keep,axis=1)
frac=1.0
while True:
    sub=df[df.h< int(1000*frac)]
    npair=sub.groupby(["smi","up"]).ngroups
    ntri=npair + len(sub)*4
    if ntri<=2_000_000 or frac<0.02: break
    frac*=0.8
sub=df[df.h< int(1000*frac)].copy()
pe=np.quantile(sub["p"],[.25,.5,.75])
def qbin(v):
    for i,e in enumerate(pe):
        if v<e: return QL[i]
    return QL[-1]
rows=[]
def add(h,r,t,ht,rt,tt,hty,tty):
    rows.append(dict(head_id=h,relation_id=r,tail_id=t,head_text=ht,relation_text=rt,tail_text=tt,
        head_type=hty,tail_type=tty,source_domain="bindingdb",provenance="bindingdb#"+r,year="",doi=""))
seen=set()
for e in sub.itertuples(index=False):
    m="mol:"+e.smi; tg="target:"+e.up; b=f"bind:{hashlib.blake2b((e.smi+e.up+e.at).encode(),digest_size=6).hexdigest()}"
    if (m,tg) not in seen:
        add(m,"binds_target",tg,e.smi,"binds target",e.up,"Molecule","Protein"); seen.add((m,tg))
    add(b,"of_compound",m,e.at,"of compound",e.smi,"Binding","Molecule")
    add(b,"on_target",tg,e.at,"on target",e.up,"Binding","Protein")
    add(b,"has_affinity_bin","bin:affinity_"+qbin(e.p),e.at,"has affinity bin",qbin(e.p),"Binding","Bin")
    add(b,"of_affinity_type","class:affinitytype/"+e.at,e.at,"of affinity type",e.at,"Binding","Class")
t=pd.DataFrame(rows)
if len(t)>2_000_000: t=t.iloc[:2_000_000]
t.to_parquet(OUT+"/triples.parquet",index=False)
ent={}
for _,r in t.iterrows(): ent[r.head_id]=(r.head_text,r.head_type); ent[r.tail_id]=(r.tail_text,r.tail_type)
pd.DataFrame([(k,v[0],v[1]) for k,v in ent.items()],columns=["id","text","type"]).to_csv(OUT+"/entities.tsv",sep="\t",index=False)
t[["relation_id","relation_text"]].drop_duplicates().to_csv(OUT+"/relations.tsv",sep="\t",index=False)
print(f"triples={len(t)} entities={len(ent)} relations={t.relation_id.nunique()} kept_frac={frac:.3f} bindings={len(sub)}")
