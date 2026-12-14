"""Phase 0 — zeosyn harvest (zeolite hydrothermal-synthesis ROUTE knowledge graph).

Source
------
ZeoSyn: A Comprehensive Zeolite Synthesis Dataset Enabling Machine-Learning Rationalization
of Hydrothermal Parameters.  Pan, E. et al., ACS Central Science 10, 729-743 (2024).
  paper  : https://doi.org/10.1021/acscentsci.4c00297
  repo   : https://github.com/eltonpan/zeosyn_dataset  (branch `master`)
  data   : dataset/ZEOSYN.xlsx (11 MB, 30,164 rows -> 23,961 complete synthesis routes),
           dataset/zeolite_descriptors.csv (262 IZA frameworks),
           dataset/osda_descriptors.csv    (843 OSDAs, RDKit/3D descriptors)

License
-------
MIT (repo LICENSE, verbatim first lines):
    MIT License
    Copyright (c) 2023 Elton Pan
    Copyright (c) 2021 Haoyan Huo
MIT permits redistribution of derived data with attribution -> allowed by harvest conventions §6.

Download
--------
    curl -L -o data/raw/zeosyn/ZEOSYN.xlsx \
      https://raw.githubusercontent.com/eltonpan/zeosyn_dataset/master/dataset/ZEOSYN.xlsx
    curl -L -o data/raw/zeosyn/zeolite_descriptors.csv \
      https://raw.githubusercontent.com/eltonpan/zeosyn_dataset/master/dataset/zeolite_descriptors.csv
    curl -L -o data/raw/zeosyn/osda_descriptors.csv \
      https://raw.githubusercontent.com/eltonpan/zeosyn_dataset/master/dataset/osda_descriptors.csv

WHY THIS KG EXISTS: PROCESS AS A FIRST-CLASS RELATION
-----------------------------------------------------
The existing 37-KG corpus is entirely "material --has-property--> value".  ZeoSyn is a
*procedural* dataset: each row is a hydrothermal recipe (gel composition + organic
structure-directing agent + aging/crystallisation schedule) that YIELDS a zeolite
framework.  We therefore make the synthesis route itself a node (`proc:zeosyn_#####`,
type `SynthesisRoute`) — i.e. the route is a reified process event in the sense of
harvest conventions §4 — and hang reagents, conditions and outcomes off it as verbs:

    proc:zeosyn_00042 --uses_osda-->                  mol:<canonical SMILES>
    proc:zeosyn_00042 --uses_precursor-->             mat:teos
    proc:zeosyn_00042 --contains_gel_element-->       elem:si
    proc:zeosyn_00042 --has_gel_chemistry-->          class:aluminosilicate_gel
    proc:zeosyn_00042 --has_si_al_ratio-->            bin:si_al_ratio_10_25
    proc:zeosyn_00042 --crystallized_at_temperature-->bin:cryst_temp_150_175_c
    proc:zeosyn_00042 --crystallized_for_time-->      bin:cryst_time_24_72_h
    proc:zeosyn_00042 --yields_framework-->           class:cha_framework
    proc:zeosyn_00042 --reported_in-->                pub:10.1021/...

plus two deduplicated "entity-descriptor" sub-graphs (262 frameworks, 843 OSDAs) so the
framework and OSDA nodes are not bare ids.

BINNING (harvest conventions §3) — all edges are PHYSICALLY MEANINGFUL, not quantiles:
  Si/Al             1, 2, 5, 10, 25, 50, 100      (classic zeolite composition regimes)
  H2O/Si            5, 10, 20, 30, 50, 100        (dense gel -> dilute)
  OH/Si             0.05, 0.1, 0.2, 0.3, 0.5, 1.0 (mineraliser regimes)
  SDA/Si            0.05, 0.1, 0.2, 0.3, 0.5, 1.0
  cryst temperature 80, 100, 120, 140, 160, 175, 200, 250 C
  cryst time        6, 12, 24, 72, 168, 336, 720 h
  aging temperature 25, 40, 60, 80, 100, 150 C   (only when aging_time > 0)
  aging time        1, 6, 24, 72, 168 h
  gel pH            7, 9, 10, 11, 12, 13
  framework density 12, 14, 16, 18, 20 T/1000A^3 ; free sphere 3, 4, 5, 6, 8 A
  OSDA volume       100, 150, 200, 250, 300, 400 A^3 ; rot. bonds 0, 2, 4, 6, 10

Run
---
    python data_pipeline/harvest_zeosyn.py
"""
from __future__ import annotations

import ast
import os
import re

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "zeosyn")
PROC = os.path.join(DATA_ROOT, "processed", "zeosyn")
KG = "zeosyn"

# gel-composition columns that are element/oxide molar fractions
ELEMENT_COLS = ["Si", "Al", "P", "Na", "K", "Li", "Sr", "Rb", "Cs", "Ba", "Ca", "F", "Ge",
                "Ti", "In", "B", "Mg", "Ga", "Ni", "Mn", "Fe", "Co", "Cr", "Zn", "Nb",
                "Be", "W", "Ce", "Cu", "Sn", "Gd", "La", "Y", "Dy", "Sm", "Ag", "Cd",
                "Zr", "V", "Ta", "Ru", "Hf", "Yb", "Tl", "As"]

# outcomes that are not a crystalline material
NON_PHASE = {"amorphous", "dense", "unknown", "layered", "unreacted", "gel", "none",
             "no product", "amorphous/dense", "not reported"}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _slug(text) -> str:
    """Deterministic lowercase id slug."""
    t = str(text).strip().lower()
    t = re.sub(r"\s+", "_", t)
    t = re.sub(r"[^a-z0-9._+()/\-]", "", t)
    return t.strip("_")


def _bin(value, edges, prop, unit, unit_text):
    """Bin a float into `bin:<prop>_<lo>_<hi>_<unit>`. Returns (id, text) or None."""
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return None
    lo = None
    for e in edges:
        if value < e:
            hi = e
            break
        lo = e
    else:
        hi = None

    def _n(x):
        return ("%g" % x).replace(".", "p").replace("-", "neg")

    if lo is None:
        bid, txt = f"bin:{prop}_lt_{_n(hi)}_{unit}", f"< {hi:g} {unit_text}"
    elif hi is None:
        bid, txt = f"bin:{prop}_gt_{_n(lo)}_{unit}", f"> {lo:g} {unit_text}"
    else:
        bid, txt = f"bin:{prop}_{_n(lo)}_{_n(hi)}_{unit}", f"{lo:g}-{hi:g} {unit_text}"
    return bid, txt


def _f(v):
    """Float or None."""
    try:
        x = float(v)
        return x if np.isfinite(x) else None
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
def build() -> dict:
    df = pd.read_excel(os.path.join(RAW, "ZEOSYN.xlsx"))
    # ZEOSYN.xlsx has blank spacer rows between literature reports; the 23,961 real
    # routes are exactly the rows with a parsed gel composition.
    df = df[df["Si"].notna()].reset_index(drop=True)

    zeo = pd.read_csv(os.path.join(RAW, "zeolite_descriptors.csv"))
    osda = pd.read_csv(os.path.join(RAW, "osda_descriptors.csv"))

    rows: list[dict] = []
    seen: set[tuple] = set()

    def add(h, r, t, ht, rt, tt, hty, tty, prov, year="", doi=""):
        if h == t:
            return
        key = (h, r, t)
        if key in seen:
            return
        seen.add(key)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty, tail_type=tty,
                         source_domain=KG, provenance=prov, year=year, doi=doi))

    # ---- framework / OSDA text lookups (built first so route edges get nice labels)
    fw_text = {}
    for _, z in zeo.iterrows():
        code = str(z.get("iza") or "").strip()
        if code and code.lower() != "nan":
            fw_text[code.upper()] = f"{code.upper()} framework"

    osda_name = {}   # smiles -> a human-readable OSDA name (first seen)
    for col in ("osda1", "osda2", "osda3"):
        s = df[[col, f"{col} smiles"]].dropna()
        for name, smi in s.itertuples(index=False):
            smi = str(smi).strip()
            if smi and smi.lower() != "nan" and smi not in osda_name:
                osda_name[smi] = str(name).strip()

    # =======================================================================
    # 1. one node per synthesis ROUTE
    # =======================================================================
    n_routes = 0
    for i, rec in df.iterrows():
        pid = f"proc:zeosyn_{i:05d}"
        doi = str(rec.get("doi") or "").strip()
        doi = "" if doi.lower() in ("nan", "none") else doi
        yr = _f(rec.get("year"))
        year = str(int(yr)) if yr and 1900 < yr < 2100 else ""
        prov = f"zeosyn#row:{i}"
        ptxt = f"zeolite synthesis route {i}"
        n_routes += 1

        # -- 1a. outcome: IZA framework code(s) --------------------------------
        for col, rel, reltxt in (("Code1", "yields_framework", "yields framework"),
                                 ("Code2", "yields_secondary_framework", "yields secondary framework"),
                                 ("Code3", "yields_secondary_framework", "yields secondary framework")):
            code = str(rec.get(col) or "").strip().upper()
            if code and code != "NAN":
                cid = f"class:{_slug(code)}_framework"
                add(pid, rel, cid, ptxt, reltxt, fw_text.get(code, f"{code} framework"),
                    "SynthesisRoute", "ZeoliteFramework", prov, year, doi)

        # -- 1b. outcome: named product phase ----------------------------------
        for col in ("product1", "product2", "product3"):
            p = str(rec.get(col) or "").strip()
            if not p or p.lower() == "nan":
                continue
            if p.lower() in NON_PHASE:
                add(pid, "yields_phase", f"class:{_slug(p)}_phase", ptxt, "yields phase",
                    p, "SynthesisRoute", "PhaseOutcome", prov, year, doi)
            else:
                add(pid, "yields_product", f"mat:{_slug(p)}", ptxt, "yields product", p,
                    "SynthesisRoute", "Material", prov, year, doi)

        # -- 1c. organic structure-directing agents ----------------------------
        for col in ("osda1", "osda2", "osda3"):
            smi = str(rec.get(f"{col} smiles") or "").strip()
            nm = str(rec.get(col) or "").strip()
            if smi and smi.lower() != "nan":
                mid, mtxt = f"mol:{smi}", (osda_name.get(smi) or nm or smi)
            elif nm and nm.lower() != "nan":
                mid, mtxt = f"mol:name_{_slug(nm)}", nm
            else:
                continue
            add(pid, "uses_osda", mid, ptxt, "uses osda", mtxt,
                "SynthesisRoute", "Molecule", prov, year, doi)

        # -- 1d. precursors (comma-separated reagent list) ----------------------
        pre = str(rec.get("precursors") or "").strip()
        if pre and pre.lower() != "nan":
            for part in pre.split(","):
                part = part.strip()
                if 1 < len(part) < 60:
                    add(pid, "uses_precursor", f"mat:{_slug(part)}", ptxt, "uses precursor",
                        part, "SynthesisRoute", "Material", prov, year, doi)

        # -- 1e. seed crystals --------------------------------------------------
        seed = str(rec.get("Seed_type") or "").strip()
        if seed and seed.lower() not in ("nan", "0", "none"):
            add(pid, "uses_seed", f"mat:{_slug(seed)}", ptxt, "uses seed", seed,
                "SynthesisRoute", "Material", prov, year, doi)

        # -- 1f. gel elements ----------------------------------------------------
        comp = {}
        for el in ELEMENT_COLS:
            v = _f(rec.get(el))
            if v and v > 0:
                comp[el] = v
                add(pid, "contains_gel_element", f"elem:{el.lower()}", ptxt,
                    "contains gel element", el, "SynthesisRoute", "Element", prov, year, doi)

        # -- 1g. gel chemistry class ---------------------------------------------
        si, al, p_, ge = comp.get("Si", 0), comp.get("Al", 0), comp.get("P", 0), comp.get("Ge", 0)
        if si and al and p_:
            gel = "silicoaluminophosphate_gel"
        elif al and p_:
            gel = "aluminophosphate_gel"
        elif si and al:
            gel = "aluminosilicate_gel"
        elif si and ge:
            gel = "germanosilicate_gel"
        elif si:
            gel = "pure_silica_gel"
        else:
            gel = None
        if gel:
            add(pid, "has_gel_chemistry", f"class:{gel}", ptxt, "has gel chemistry",
                gel.replace("_", " "), "SynthesisRoute", "GelChemistry", prov, year, doi)
        if comp.get("F", 0) > 0:
            add(pid, "uses_mineralizer", "class:fluoride_mineralizer", ptxt,
                "uses mineralizer", "fluoride", "SynthesisRoute", "Class", prov, year, doi)
        if _f(rec.get("OH")) and _f(rec.get("OH")) > 0:
            add(pid, "uses_mineralizer", "class:hydroxide_mineralizer", ptxt,
                "uses mineralizer", "hydroxide", "SynthesisRoute", "Class", prov, year, doi)

        # -- 1h. gel ratios (binned) ---------------------------------------------
        sda = sum(_f(rec.get(c)) or 0.0 for c in ("sda1", "sda2", "sda3"))
        ratios = [
            ("has_si_al_ratio", "has si al ratio", (si / al) if (si and al) else None,
             [1, 2, 5, 10, 25, 50, 100], "si_al_ratio", "molar", "Si/Al"),
            ("has_h2o_si_ratio", "has h2o si ratio",
             (_f(rec.get("H2O")) / si) if (si and _f(rec.get("H2O"))) else None,
             [5, 10, 20, 30, 50, 100], "h2o_si_ratio", "molar", "H2O/Si"),
            ("has_oh_si_ratio", "has oh si ratio",
             (_f(rec.get("OH")) / si) if (si and _f(rec.get("OH"))) else None,
             [0.05, 0.1, 0.2, 0.3, 0.5, 1.0], "oh_si_ratio", "molar", "OH/Si"),
            ("has_sda_si_ratio", "has sda si ratio", (sda / si) if (si and sda) else None,
             [0.05, 0.1, 0.2, 0.3, 0.5, 1.0], "sda_si_ratio", "molar", "SDA/Si"),
        ]
        for rel, reltxt, val, edges, prop, unit, unit_txt in ratios:
            if val is None or val <= 0:
                continue
            b = _bin(val, edges, prop, unit, unit_txt)
            if b:
                add(pid, rel, b[0], ptxt, reltxt, b[1], "SynthesisRoute", "Bin",
                    prov, year, doi)

        # -- 1i. thermal schedule (binned) ----------------------------------------
        ct = _f(rec.get("cryst_temp"))
        if ct is not None and 0 < ct <= 400:
            b = _bin(ct, [80, 100, 120, 140, 160, 175, 200, 250], "cryst_temp", "c", "°C")
            add(pid, "crystallized_at_temperature", b[0], ptxt,
                "crystallized at temperature", b[1], "SynthesisRoute", "Bin", prov, year, doi)
        cti = _f(rec.get("cryst_time"))
        if cti is not None and cti > 0:
            b = _bin(cti, [6, 12, 24, 72, 168, 336, 720], "cryst_time", "h", "h")
            add(pid, "crystallized_for_time", b[0], ptxt, "crystallized for time", b[1],
                "SynthesisRoute", "Bin", prov, year, doi)
        ati = _f(rec.get("aging_time"))
        if ati is not None and ati > 0:
            b = _bin(ati, [1, 6, 24, 72, 168], "aging_time", "h", "h")
            add(pid, "aged_for_time", b[0], ptxt, "aged for time", b[1],
                "SynthesisRoute", "Bin", prov, year, doi)
            at = _f(rec.get("aging_temp"))
            if at is not None and 0 < at <= 400:
                b = _bin(at, [25, 40, 60, 80, 100, 150], "aging_temp", "c", "°C")
                add(pid, "aged_at_temperature", b[0], ptxt, "aged at temperature", b[1],
                    "SynthesisRoute", "Bin", prov, year, doi)

        # -- 1j. gel pH ------------------------------------------------------------
        ph = _f(rec.get("pH"))
        if ph is not None and 0 < ph <= 14:
            b = _bin(ph, [7, 9, 10, 11, 12, 13], "gel_ph", "ph", "pH")
            add(pid, "has_gel_ph", b[0], ptxt, "has gel ph", b[1],
                "SynthesisRoute", "Bin", prov, year, doi)

        # -- 1k. agitation + special techniques ------------------------------------
        rot = str(rec.get("rotation") or "").strip().lower()
        if rot in ("yes", "true"):
            add(pid, "uses_agitation", "class:rotating_autoclave", ptxt, "uses agitation",
                "rotating autoclave", "SynthesisRoute", "Class", prov, year, doi)
        elif rot in ("no", "false"):
            add(pid, "uses_agitation", "class:static_autoclave", ptxt, "uses agitation",
                "static autoclave", "SynthesisRoute", "Class", prov, year, doi)
        note = str(rec.get("Notes") or "").strip().lower()
        if note and note not in ("nan", "0", "0.0"):
            add(pid, "uses_technique", f"class:{_slug(note)}", ptxt, "uses technique",
                note, "SynthesisRoute", "Class", prov, year, doi)

        # -- 1l. provenance --------------------------------------------------------
        if doi:
            add(pid, "reported_in", f"pub:{_slug(doi)}", ptxt, "reported in", doi,
                "SynthesisRoute", "Publication", prov, year, doi)

    # =======================================================================
    # 2. framework descriptor sub-graph (deduplicated, 262 IZA frameworks)
    # =======================================================================
    n_fw = 0
    for _, z in zeo.iterrows():
        code = str(z.get("iza") or "").strip().upper()
        if not code or code == "NAN":
            continue
        n_fw += 1
        fid = f"class:{_slug(code)}_framework"
        ftxt = f"{code} framework"
        prov = f"zeosyn#zeolite_descriptors:{code}"

        for cbu in (ast.literal_eval(z["cbu"]) if isinstance(z.get("cbu"), str)
                    and z["cbu"].startswith("[") else []):
            add(fid, "has_composite_building_unit", f"class:cbu_{_slug(cbu)}", ftxt,
                "has composite building unit", f"{cbu} building unit",
                "ZeoliteFramework", "BuildingUnit", prov)

        fd = _f(z.get("framework_density"))
        if fd:
            b = _bin(fd, [12, 14, 16, 18, 20], "framework_density", "t_nm3",
                     "T atoms / 1000 A^3")
            add(fid, "has_framework_density", b[0], ftxt, "has framework density", b[1],
                "ZeoliteFramework", "Bin", prov)
        lf = _f(z.get("largest_free_sphere"))
        if lf:
            b = _bin(lf, [3, 4, 5, 6, 8], "largest_free_sphere", "a", "A")
            add(fid, "has_largest_free_sphere", b[0], ftxt, "has largest free sphere",
                b[1], "ZeoliteFramework", "Bin", prov)
        rs = _f(z.get("ring_size_0"))
        if rs:
            add(fid, "has_max_ring_size", f"class:ring_size_{int(rs)}", ftxt,
                "has max ring size", f"{int(rs)}-membered ring", "ZeoliteFramework",
                "RingSize", prov)
        nc = _f(z.get("chan_num_channels"))
        if nc is not None:
            add(fid, "has_channel_count", f"class:channel_count_{int(nc)}", ftxt,
                "has channel count", f"{int(nc)} channels", "ZeoliteFramework",
                "Class", prov)
        if str(z.get("isinterrupted")).lower() == "true":
            add(fid, "has_framework_trait", "class:interrupted_framework", ftxt,
                "has framework trait", "interrupted framework", "ZeoliteFramework",
                "Class", prov)
        if str(z.get("isdisordered")).lower() == "true":
            add(fid, "has_framework_trait", "class:disordered_framework", ftxt,
                "has framework trait", "disordered framework", "ZeoliteFramework",
                "Class", prov)

    # =======================================================================
    # 3. OSDA descriptor sub-graph (deduplicated, 843 OSDAs)
    # =======================================================================
    n_osda = 0
    smi_col = "osda smiles"
    if smi_col in osda.columns:
        for _, o in osda.iterrows():
            smi = str(o.get(smi_col) or "").strip()
            if not smi or smi.lower() == "nan":
                continue
            n_osda += 1
            mid, mtxt = f"mol:{smi}", (osda_name.get(smi) or smi)
            prov = f"zeosyn#osda_descriptors:{smi}"
            v = _f(o.get("volume_mean_0"))
            if v:
                b = _bin(v, [100, 150, 200, 250, 300, 400], "osda_volume", "a3", "A^3")
                add(mid, "has_molecular_volume", b[0], mtxt, "has molecular volume",
                    b[1], "Molecule", "Bin", prov)
            nb = _f(o.get("num_rot_bonds_mean_0"))
            if nb is not None:
                b = _bin(nb, [1, 3, 5, 7, 11], "osda_rot_bonds", "count", "rotatable bonds")
                add(mid, "has_rotatable_bond_count", b[0], mtxt,
                    "has rotatable bond count", b[1], "Molecule", "Bin", prov)
            asph = _f(o.get("asphericity_mean_0"))
            if asph is not None:
                b = _bin(asph, [0.1, 0.2, 0.3, 0.4, 0.6], "osda_asphericity", "unitless",
                         "asphericity")
                add(mid, "has_asphericity", b[0], mtxt, "has asphericity", b[1],
                    "Molecule", "Bin", prov)
            mw = _f(o.get("mol_weight"))
            if mw:
                b = _bin(mw, [100, 150, 200, 250, 300, 400], "osda_mol_weight", "g_mol",
                         "g/mol")
                add(mid, "has_molecular_weight", b[0], mtxt, "has molecular weight", b[1],
                    "Molecule", "Bin", prov)
            fc = _f(o.get("formal_charge"))
            if fc is not None:
                sign = "plus" if fc > 0 else ("minus" if fc < 0 else "neutral")
                lbl = f"charge_{sign}_{abs(int(fc))}" if fc else "charge_neutral"
                add(mid, "has_formal_charge", f"class:{lbl}", mtxt, "has formal charge",
                    f"{int(fc):+d}" if fc else "0", "Molecule", "Class", prov)

    # =======================================================================
    df_out = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
        "head_type", "tail_type", "source_domain", "provenance", "year", "doi"])

    ent: dict[str, tuple[str, str]] = {}
    for c in ("head", "tail"):
        for i_, t_, ty_ in zip(df_out[f"{c}_id"], df_out[f"{c}_text"], df_out[f"{c}_type"]):
            ent.setdefault(i_, (t_, ty_))
    ent_df = (pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                           columns=["id", "text", "type"]).sort_values("id"))
    rel_df = (df_out[["relation_id", "relation_text"]].drop_duplicates()
              .sort_values("relation_id"))

    os.makedirs(PROC, exist_ok=True)
    df_out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ent_df.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rel_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    stats = dict(n_routes=n_routes, n_frameworks=n_fw, n_osdas=n_osda,
                 n_triples=len(df_out), n_entities=len(ent_df), n_relations=len(rel_df),
                 year_filled=int((df_out.year != "").sum()),
                 doi_filled=int((df_out.doi != "").sum()))
    print("[build]", stats)
    print("[build] entity types:", ent_df["type"].value_counts().to_dict())
    print("[build] relations:", rel_df.relation_id.tolist())
    return stats


if __name__ == "__main__":
    build()
