"""USGS ANSS ComCat earthquake catalog -> KG. M>=5 since 1900, FDSN decade-chunk CSV.
Source: https://earthquake.usgs.gov/fdsnws/event/1/  License: US-Gov public domain (DOI 10.5066/F7MS3QZH).
Reproduce: download decade CSVs to data/raw/usgs_comcat/csv/eq_<startyear>.csv (minmagnitude=5,
10-year windows 1900-2029, format=csv), then run this script."""
import glob, os, re, pandas as pd, numpy as np
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
CSV=os.path.join(DATA_ROOT, "raw/usgs_comcat/csv")
OUT=os.path.join(DATA_ROOT, "processed/usgs_comcat"); os.makedirs(OUT,exist_ok=True)
QL=["very-low","low","high","very-high"]
def slug(s): return re.sub(r"[^a-z0-9]+","_",str(s).strip().lower()).strip("_") or "unknown"
def qbin(v,edges):
    for i,e in enumerate(edges):
        if v<e: return QL[i]
    return QL[-1]
df=pd.concat([pd.read_csv(f) for f in sorted(glob.glob(CSV+"/eq_*.csv"))],ignore_index=True)
df=df.dropna(subset=["id","mag"]).drop_duplicates("id")
df["depth"]=pd.to_numeric(df["depth"],errors="coerce")
df["year"]=pd.to_datetime(df["time"],errors="coerce",utc=True).dt.year
df=df.dropna(subset=["year"]); df["year"]=df["year"].astype(int)
mag_e=np.quantile(df["mag"],[.25,.5,.75]); dep=df["depth"].dropna(); dep_e=np.quantile(dep,[.25,.5,.75])
rows=[]
def add(h,r,t,ht,rt,tt,hty,tty,yr):
    rows.append(dict(head_id=h,relation_id=r,tail_id=t,head_text=ht,relation_text=rt,tail_text=tt,
        head_type=hty,tail_type=tty,source_domain="usgs_comcat",provenance="comcat#"+h.split(":")[1],
        year=yr,doi=""))
for e in df.itertuples(index=False):
    q="quake:"+str(e.id); yr=int(e.year); dec=(yr//10)*10
    add(q,"has_magnitude_bin","bin:magnitude_"+qbin(e.mag,mag_e),str(e.id),"has magnitude bin",qbin(e.mag,mag_e),"Earthquake","Bin",yr)
    if pd.notna(e.depth):
        add(q,"has_depth_bin","bin:depth_"+qbin(e.depth,dep_e),str(e.id),"has depth bin",qbin(e.depth,dep_e),"Earthquake","Bin",yr)
    add(q,"occurred_in_decade","class:decade/"+str(dec),str(e.id),"occurred in decade",str(dec)+"s","Earthquake","Class",yr)
    place=str(getattr(e,"place","") or ""); reg=place.split(",")[-1].strip() if "," in place else (place or "unknown")
    add(q,"located_in_region","class:region/"+slug(reg),str(e.id),"located in region",reg or "unknown","Earthquake","Class",yr)
    mt=str(getattr(e,"magType","") or "unknown")
    add(q,"measured_with_magtype","class:magtype/"+slug(mt),str(e.id),"measured with magtype",mt,"Earthquake","Class",yr)
t=pd.DataFrame(rows)
if len(t)>2_000_000: t=t.iloc[:2_000_000]
t.to_parquet(OUT+"/triples.parquet",index=False)
ent={}
for _,r in t.iterrows():
    ent[r.head_id]=(r.head_text,r.head_type); ent[r.tail_id]=(r.tail_text,r.tail_type)
pd.DataFrame([(k,v[0],v[1]) for k,v in ent.items()],columns=["id","text","type"]).to_csv(OUT+"/entities.tsv",sep="\t",index=False)
t[["relation_id","relation_text"]].drop_duplicates().to_csv(OUT+"/relations.tsv",sep="\t",index=False)
print(f"triples={len(t)} entities={len(ent)} relations={t.relation_id.nunique()} events={len(df)}")
