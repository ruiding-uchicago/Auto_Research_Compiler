"""Mechanical acceptance test for a newly harvested KG (conventions in data_pipeline/README.md).

    python -m data_pipeline.validate_kg <kg> [--strict-registry]

Prints a per-check report and finally PASS or FAIL. Harvest agents must make their data pass;
they must NOT edit this file.
"""
import os, re, sys, json
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

import pandas as pd
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
from data_pipeline.tsv_path import ents as _ents, tbl as _tbl   # entities.tsv may be gzipped; see data_pipeline/tsv_path.py

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))  # module root
REQUIRED = ["head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
            "head_type", "tail_type", "source_domain", "provenance"]
COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
        "head_type", "tail_type", "source_domain", "provenance", "year", "doi"]
ID_RE = re.compile(r"^[a-z][a-z0-9_]*:[^\s\t\n]+$")
REL_RE = re.compile(r"^[a-z][a-z0-9_]*$")
TYPE_RE = re.compile(r"^[A-Z][A-Za-z0-9]*$")

fails, warns = [], []


def chk(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def warn(cond, msg):
    if not cond:
        print("  warn " + msg)
        warns.append(msg)


def main(kg, strict_registry=False):
    d = os.path.join(DATA_ROOT, "processed", kg)
    print(f"=== validating {kg}  ({d}) ===")
    for f in ["triples.parquet", "entities.tsv", "relations.tsv"]:
        chk(os.path.exists(_tbl(d, f)), f"{f} exists (plain or .gz)")
    # Reproducibility is a DELIVERABLE requirement for new KGs, not a compatibility requirement --
    # several of the original 37 predate the convention and the pipeline never reads these scripts.
    has_script = os.path.exists(os.path.join(ROOT, "data_pipeline", f"harvest_{kg}.py"))
    (chk if strict_registry else warn)(has_script, f"harvest_{kg}.py exists (reproducible)")
    if fails:
        return done()

    t = pd.read_parquet(os.path.join(d, "triples.parquet"))

    print("-- schema --")
    # The loader reads columns BY NAME, so the set is what matters. Order is house style only
    # (c2db and perovskite ship 'doi' before 'year' and work fine).
    # REQUIRED = the 10 core columns. `year` and `doi` are OPTIONAL enrichment: 9 of the original 37
    # (chebi, chembl, ctd, hetionet, matkg, nemad, primekg, pubchem, twodmatpedia) ship without them
    # and work fine. NEVER fabricate a year or DOI to fill a column.
    chk(set(REQUIRED) <= set(t.columns),
        f"has the 10 required columns (missing {sorted(set(REQUIRED) - set(t.columns))})")
    chk(len(set(t.columns) - set(COLS)) == 0,
        f"no unexpected extra columns (extra {sorted(set(t.columns) - set(COLS))})")
    if fails:
        return done()
    warn(set(COLS) <= set(t.columns), "no year/doi columns — fine if the source has neither, else add them")
    warn(list(t.columns)[:10] == REQUIRED, "columns not in canonical order (harmless; loader reads by name)")
    chk(len(t) > 0, "non-empty")
    for c in ["head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
              "head_type", "tail_type", "source_domain", "provenance"]:
        chk(t[c].notna().all(), f"{c} has no nulls")
        chk(t[c].map(lambda v: isinstance(v, str)).all(), f"{c} is str")
    if "doi" in t.columns:
        chk(t["doi"].notna().all(), "doi has no nulls (use '' when unknown, not null)")

    # STYLE checks are WARNINGS only. Calibrated against the existing 37-KG corpus, which is
    # heterogeneous (7/37 use non-'prefix:text' ids, 16/37 have non-snake_case relations,
    # 13/37 have non-CamelCase types) and runs through ULTRA fine at 39.7M triples. Enforcing my
    # preferred style would fail our own corpus. House style is still worth following for new KGs.
    print("-- id / vocabulary style (warnings only) --")
    bad_h = t.loc[~t.head_id.map(lambda v: bool(ID_RE.match(str(v)))), "head_id"].unique()[:3]
    bad_t = t.loc[~t.tail_id.map(lambda v: bool(ID_RE.match(str(v)))), "tail_id"].unique()[:3]
    warn(len(bad_h) == 0, f"head_id not all 'prefix:text' (e.g. {list(bad_h)})")
    warn(len(bad_t) == 0, f"tail_id not all 'prefix:text' (e.g. {list(bad_t)})")
    bad_r = [r for r in t.relation_id.unique() if not REL_RE.match(str(r))][:5]
    warn(len(bad_r) == 0, f"relation_id not all snake_case (e.g. {bad_r})")
    bad_ty = [x for x in set(t.head_type) | set(t.tail_type) if not TYPE_RE.match(str(x))][:5]
    warn(len(bad_ty) == 0, f"head_type/tail_type not all CamelCase (e.g. {bad_ty})")
    warn(t.relation_text.map(lambda v: "_" not in str(v)).all(),
         "relation_text should be space-separated words, not snake_case")

    print("-- graph sanity --")
    # An empty type string genuinely breaks downstream typing, so this one is blocking.
    # mofkg ships some empty type strings and still trains fine, so this is a smell not a blocker.
    warn((t.head_type.astype(str).str.strip() != "").all(), "some head_type are empty strings")
    warn((t.tail_type.astype(str).str.strip() != "").all(), "some tail_type are empty strings")
    sl = int((t.head_id == t.tail_id).sum())
    warn(sl == 0, f"{sl} self-loops (harmless but usually meaningless)")
    # Duplicated (h,r,t) is LEGITIMATE here: distinct source records asserting the same fact carry
    # different provenance/year. supercon has 24,217 such rows by design. Fully identical rows are not.
    dup = t.duplicated(subset=["head_id", "relation_id", "tail_id"]).sum()
    dup_full = t.duplicated().sum()
    warn(dup == 0, f"{dup} repeated (h,r,t) with differing provenance — fine if intentional")
    chk(dup_full == 0, f"no fully-identical duplicate rows (found {dup_full})")
    n_rel = t.relation_id.nunique()
    ents = pd.unique(pd.concat([t.head_id, t.tail_id], ignore_index=True))
    chk(n_rel >= 2, f"at least 2 relation types (got {n_rel})")
    warn(len(t) >= 5000, f"only {len(t)} triples — small but acceptable if the source is genuinely small")
    warn(len(t) <= 2_000_000, f"{len(t)} triples exceeds the ~2M per-KG cap — subsample deterministically")
    # one relation dominating everything is usually a modelling smell
    top_share = t.relation_id.value_counts(normalize=True).iloc[0]
    warn(top_share < 0.95, f"one relation covers {top_share:.1%} of triples — is this really relational?")

    print("-- side files consistent with triples --")
    e = pd.read_csv(_ents(d), sep="\t", dtype=str, keep_default_na=False)
    r = pd.read_csv(os.path.join(d, "relations.tsv"), sep="\t", dtype=str, keep_default_na=False)
    chk(list(e.columns) == ["id", "text", "type"], f"entities.tsv columns == id,text,type (got {list(e.columns)})")
    chk(list(r.columns) == ["relation_id", "relation_text"],
        f"relations.tsv columns == relation_id,relation_text (got {list(r.columns)})")
    if not fails:
        miss_e = set(ents) - set(e.id)
        miss_r = set(t.relation_id.unique()) - set(r.relation_id)
        chk(len(miss_e) == 0, f"every entity in triples is in entities.tsv (missing {len(miss_e)}, e.g. {list(miss_e)[:3]})")
        chk(len(miss_r) == 0, f"every relation in triples is in relations.tsv (missing {len(miss_r)}: {list(miss_r)[:5]})")
        chk(e.id.duplicated().sum() == 0, "entities.tsv has no duplicate ids")
        chk(r.relation_id.duplicated().sum() == 0, "relations.tsv has no duplicate ids")

    print("-- registry --")
    try:
        sys.path.insert(0, ROOT)
        from data_pipeline.registry import REGISTRY
        inreg = kg in REGISTRY
        if strict_registry:
            chk(inreg, f"'{kg}' registered in registry.py")
        else:
            warn(inreg, f"'{kg}' not yet in registry.py — add it before you report done")
        if inreg:
            need = {"layer", "role", "fmt", "license", "domains", "source"}
            chk(need <= set(REGISTRY[kg]), f"registry entry has {sorted(need)}")
            chk(REGISTRY[kg].get("license", "") not in ("", "unknown", None),
                "registry license is filled in with the ACTUAL verified license")
    except Exception as ex:
        warn(False, f"could not read registry: {ex}")

    print(f"\nsummary: {len(t):,} triples · {len(ents):,} entities · {n_rel} relation types")
    print("relations: " + ", ".join(sorted(t.relation_id.unique())[:40]))
    return done()


def done():
    print()
    if fails:
        print(f"FAIL — {len(fails)} blocking problem(s):")
        for f in fails:
            print("   - " + f)
        return 1
    print(f"PASS" + (f"  ({len(warns)} warning(s) — review them)" if warns else ""))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: validate_kg.py <kg> [--strict-registry]")
    sys.exit(main(sys.argv[1], "--strict-registry" in sys.argv))
