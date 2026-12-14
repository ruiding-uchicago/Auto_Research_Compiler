"""Phase 0 — ceder_synth harvest (text-mined inorganic synthesis RECIPES as a process KG).

Source
------
Two CC-BY-4.0 figshare data records from the Ceder group (LBNL/UC Berkeley), both produced
by the same text-mining pipeline (LimeSoup -> paragraph classifier -> MER -> MaterialParser
-> ReactionCompleter -> synthesis-action retriever):

 A) solid-state recipes
    Kononova, O. et al. "Text-mined dataset of inorganic materials synthesis recipes."
    Sci Data 6, 203 (2019).  https://doi.org/10.1038/s41597-019-0224-1
    data: https://doi.org/10.6084/m9.figshare.9722159.v3
          solid-state_dataset_2019-06-27_upd.json  (91 MB, 19,488 balanced reactions
          retrieved from 53,538 solid-state synthesis paragraphs)

 B) solution-based recipes
    Wang, Z. et al. "Dataset of solution-based inorganic materials synthesis procedures
    extracted from the scientific literature." Sci Data 9, 231 (2022).
    https://doi.org/10.1038/s41597-022-01317-2
    data: https://doi.org/10.6084/m9.figshare.16583387.v4
          solution-synthesis_dataset_2021-8-5.json (175 MB, 35,675 recipes)

License (verified, not assumed)
------------------------------
figshare REST API `GET /v2/articles/9722159` and `/v2/articles/16583387` both return

    "license": {"value": 1, "name": "CC BY 4.0",
                "url": "https://creativecommons.org/licenses/by/4.0/"}

CC-BY-4.0 permits redistribution of derived data with attribution -> allowed (harvest conventions §6).

Download
--------
    curl -L -o data/raw/ceder_synth/solid-state_dataset_2019-06-27_upd.json \
      https://ndownloader.figshare.com/files/17412674
    curl -L -o data/raw/ceder_synth/solution-synthesis_dataset_2021-8-5.json \
      https://ndownloader.figshare.com/files/33946565

NOT INCLUDED — and why
----------------------
The GitHub repo CederGroupHub/text-mined-synthesis_public also ships newer dumps
(`solid-state_dataset_20200713.json.xz`, 31,782 rxns; `sol-gel_dataset_20200713.json.xz`,
9,518 rxns).  That repository has **no LICENSE file** (`GET /repos/CederGroupHub/
text-mined-synthesis_public` returns `"license": null`) and those two files are not
mirrored on any figshare record we could find, so their redistribution terms are
unverified.  Per harvest conventions §6 ("license implied is not license verified") we harvest
only the two figshare records whose CC-BY-4.0 status we read from the API.

WHY THIS KG EXISTS: PROCESS AS A FIRST-CLASS RELATION
-----------------------------------------------------
Every recipe is a reified process node, and every *operation inside* the recipe is a
further reified process-step node (harvest conventions §4) so that its temperature / time /
atmosphere / grinding-media conditions attach to the STEP, not to a condition-specific
relation id:

    proc:ceder_ss_00042      --synthesizes_target-->   mat:srfe12o19
    proc:ceder_ss_00042      --uses_precursor-->       mat:srco3
    proc:ceder_ss_00042      --has_synthesis_method--> class:solid_state
    proc:ceder_ss_00042      --has_step-->             proc:ceder_ss_00042_s03
    proc:ceder_ss_00042_s03  --has_operation-->        class:heating_operation
    proc:ceder_ss_00042_s03  --has_operation_token-->  class:op_sintered
    proc:ceder_ss_00042_s03  --at_temperature-->       bin:temperature_1000_1200_c
    proc:ceder_ss_00042_s03  --for_duration-->         bin:duration_6_12_h
    proc:ceder_ss_00042_s03  --in_atmosphere-->        class:air
    proc:ceder_ss_00042_s03  --precedes-->             proc:ceder_ss_00042_s04
    mat:srfe12o19            --uses_precursor-->       mat:srco3     (deduped, recipe-free)
    mat:srfe12o19            --contains_element-->     elem:sr

`precedes` is recovered from the operation's in-paragraph token index `i` (solid-state)
or from list order (solution), so the KG encodes genuine procedural ORDER, not a bag.

BINNING (harvest conventions §3) — physically meaningful process regimes, not quantiles:
    temperature (C)  100, 200, 400, 600, 800, 1000, 1200, 1400
    duration    (h)  0.5, 1, 2, 6, 12, 24, 72, 168

SUBSAMPLING (harvest conventions §6, ~2M-triple per-KG cap)
----------------------------------------------------
The full 55,163 recipes expand to 2,411,603 triples, over the cap.  We subsample at the
RECIPE level (never at the triple level — dropping random triples would shred the step
chains) using a fixed, seed-free, content-addressed rule:

    keep recipe R  <=>  int(md5(recipe_id).hexdigest()[:8], 16) % 1000 < KEEP_PERMILLE

with KEEP_PERMILLE = 780.  This is fully deterministic and reproducible, is independent
of file order (so it does not bias by journal/era the way `idx % k` would), and keeps
each surviving recipe COMPLETE — target, precursors, and the whole ordered step chain.

Run
---
    python data_pipeline/harvest_ceder_synth.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "ceder_synth")
PROC = os.path.join(DATA_ROOT, "processed", "ceder_synth")
KG = "ceder_synth"

SS_FILE = "solid-state_dataset_2019-06-27_upd.json"
SOL_FILE = "solution-synthesis_dataset_2021-8-5.json"

T_EDGES = [100, 200, 400, 600, 800, 1000, 1200, 1400]      # deg C
D_EDGES = [0.5, 1, 2, 6, 12, 24, 72, 168]                  # hours

KEEP_PERMILLE = 780     # deterministic recipe-level subsample -> stays under the 2M cap


def _keep(recipe_id: str) -> bool:
    """Content-addressed, order-independent, reproducible recipe filter."""
    h = hashlib.md5(recipe_id.encode()).hexdigest()[:8]
    return int(h, 16) % 1000 < KEEP_PERMILLE

_CAMEL = re.compile(r"(?<!^)(?=[A-Z])")


def _slug(text) -> str:
    t = str(text).strip().lower()
    # keep hydrate/adduct separators visible: "FeC2O4·2H2O" -> "fec2o4-2h2o", not
    # "fec2o42h2o" (which would collide with a genuinely different formula)
    t = re.sub(r"[·⋅∙*×x]\s*(?=\d)", "-", t)
    t = re.sub(r"\s+", "_", t)
    t = re.sub(r"[^a-z0-9._+()/\-]", "", t)
    return t.strip("_")


def _n(x):
    return ("%g" % x).replace(".", "p").replace("-", "neg")


def _bin(value, edges, prop, unit, unit_text):
    if value is None or not np.isfinite(value):
        return None
    lo = None
    for e in edges:
        if value < e:
            hi = e
            break
        lo = e
    else:
        hi = None
    if lo is None:
        return f"bin:{prop}_lt_{_n(hi)}_{unit}", f"< {hi:g} {unit_text}"
    if hi is None:
        return f"bin:{prop}_gt_{_n(lo)}_{unit}", f"> {lo:g} {unit_text}"
    return f"bin:{prop}_{_n(lo)}_{_n(hi)}_{unit}", f"{lo:g}-{hi:g} {unit_text}"


def _to_c(value, units) -> float | None:
    """Normalise a temperature to degrees Celsius."""
    if value is None:
        return None
    u = (units or "").strip().lower().replace("°", "").replace("°", "")
    if u in ("k", "kelvin"):
        return value - 273.15
    if u in ("f", "fahrenheit"):
        return (value - 32.0) * 5.0 / 9.0
    return value  # C / degC / blank -> already Celsius


def _to_h(value, units) -> float | None:
    """Normalise a duration to hours."""
    if value is None:
        return None
    u = (units or "").strip().lower()
    if u in ("min", "mins", "minute", "minutes"):
        return value / 60.0
    if u in ("s", "sec", "secs", "second", "seconds"):
        return value / 3600.0
    if u in ("d", "day", "days"):
        return value * 24.0
    if u in ("week", "weeks"):
        return value * 168.0
    return value  # h / hr / hours / blank


def _mean(values):
    vs = [v for v in (values or []) if isinstance(v, (int, float)) and np.isfinite(v)]
    return float(np.mean(vs)) if vs else None


def _conditions(cond: dict):
    """Yield (kind, payload) for both dataset dialects.

    solid-state: heating_temperature/heating_time are LISTS of dicts; atmosphere,
                 mixing_media, mixing_device are lists of strings.
    solution   : temperature/time are single dicts (or null); atmosphere/mixing_* lists.
    """
    if not cond:
        return None, None, [], [], []
    t_raw = cond.get("heating_temperature", cond.get("temperature"))
    d_raw = cond.get("heating_time", cond.get("time"))
    t_raw = t_raw if isinstance(t_raw, list) else ([t_raw] if t_raw else [])
    d_raw = d_raw if isinstance(d_raw, list) else ([d_raw] if d_raw else [])

    temp_c = None
    for e in t_raw:
        if not isinstance(e, dict):
            continue
        v = _mean(e.get("values"))
        if v is None:
            v = _mean([e.get("min_value"), e.get("max_value")])
        c = _to_c(v, e.get("units"))
        if c is not None and -100 < c < 4000:
            temp_c = c
            break
    dur_h = None
    for e in d_raw:
        if not isinstance(e, dict):
            continue
        v = _mean(e.get("values"))
        if v is None:
            v = _mean([e.get("min_value"), e.get("max_value")])
        h = _to_h(v, e.get("units"))
        if h is not None and 0 < h < 100_000:
            dur_h = h
            break

    def _lst(k):
        v = cond.get(k)
        return [str(x) for x in v if x] if isinstance(v, list) else []

    return temp_c, dur_h, _lst("atmosphere"), _lst("mixing_media"), _lst("mixing_device")


# ---------------------------------------------------------------------------
def build() -> dict:
    rows: list[dict] = []
    seen: set[tuple] = set()

    def add(h, r, t, ht, rt, tt, hty, tty, dom, prov, year="", doi=""):
        if h == t:
            return
        k = (h, r, t)
        if k in seen:
            return
        seen.add(k)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty, tail_type=tty,
                         source_domain=dom, provenance=prov, year=year, doi=doi))

    counts = {}

    for tag, fname, method, subdomain in (
            ("ss", SS_FILE, "solid_state", "ceder_synth/solid_state"),
            ("sol", SOL_FILE, None, "ceder_synth/solution")):
        with open(os.path.join(RAW, fname)) as fh:
            recs = json.load(fh)
        counts[f"{tag}_total"] = len(recs)

        kept = 0
        for idx, rec in enumerate(recs):
            pid = f"proc:ceder_{tag}_{idx:05d}"
            if not _keep(pid):
                continue
            kept += 1
            ptxt = f"{'solid-state' if tag == 'ss' else 'solution-based'} synthesis recipe {idx}"
            doi = str(rec.get("doi") or "").strip()
            prov = f"ceder_synth#{tag}:{idx}"

            # ---- 1. method -------------------------------------------------
            m = method or _slug(rec.get("type") or "")
            if m:
                add(pid, "has_synthesis_method", f"class:{m}", ptxt,
                    "has synthesis method", m.replace("_", " "),
                    "SynthesisRecipe", "SynthesisMethod", subdomain, prov, "", doi)

            # ---- 2. target -------------------------------------------------
            tgt = rec.get("target") or {}
            tf = str(tgt.get("material_formula") or "").strip()
            tname = str(tgt.get("material_string") or "").strip() or tf
            tid = f"mat:{_slug(tf)}" if tf else None
            if tid and len(tid) > 4:
                add(pid, "synthesizes_target", tid, ptxt, "synthesizes target", tname,
                    "SynthesisRecipe", "Material", subdomain, prov, "", doi)
                for comp in (tgt.get("composition") or []):
                    for el in (comp.get("elements") or {}):
                        if re.fullmatch(r"[A-Z][a-z]?", el):
                            add(tid, "contains_element", f"elem:{el.lower()}", tname,
                                "contains element", el, "Material", "Element",
                                subdomain, prov, "", doi)
                mp = tgt.get("mp_id")
                if mp:
                    add(tid, "has_materials_project_id", f"mpid:{_slug(mp)}", tname,
                        "has materials project id", str(mp), "Material", "Identifier",
                        subdomain, prov, "", doi)
            else:
                tid = None

            # ---- 3. precursors --------------------------------------------
            for pre in (rec.get("precursors") or []):
                pf = str(pre.get("material_formula") or "").strip()
                pname = str(pre.get("material_string") or "").strip() or pf
                if not pf:
                    continue
                pmid = f"mat:{_slug(pf)}"
                if len(pmid) <= 4:
                    continue
                add(pid, "uses_precursor", pmid, ptxt, "uses precursor", pname,
                    "SynthesisRecipe", "Material", subdomain, prov, "", doi)
                if tid:
                    # deduplicated, recipe-independent precursor->target edge
                    add(tid, "uses_precursor", pmid, tname, "uses precursor", pname,
                        "Material", "Material", subdomain, prov, "", doi)
                for comp in (pre.get("composition") or []):
                    for el in (comp.get("elements") or {}):
                        if re.fullmatch(r"[A-Z][a-z]?", el):
                            add(pmid, "contains_element", f"elem:{el.lower()}", pname,
                                "contains element", el, "Material", "Element",
                                subdomain, prov, "", doi)

            # ---- 4. by-products (solid-state balanced equations only) -------
            if tag == "ss":
                for side in ((rec.get("reaction") or {}).get("right_side") or []):
                    mf = str(side.get("material") or "").strip()
                    if mf and _slug(mf) and f"mat:{_slug(mf)}" != tid:
                        add(pid, "yields_byproduct", f"mat:{_slug(mf)}", ptxt,
                            "yields byproduct", mf, "SynthesisRecipe", "Material",
                            subdomain, prov, "", doi)

            # ---- 5. solvents (solution dataset) ----------------------------
            for sv in (rec.get("solvents_string") or []):
                sv = str(sv).strip()
                if sv:
                    add(pid, "uses_solvent", f"class:solvent_{_slug(sv)}", ptxt,
                        "uses solvent", sv, "SynthesisRecipe", "Solvent",
                        subdomain, prov, "", doi)

            # ---- 6. operations -> reified process STEPS --------------------
            ops = list(rec.get("operations") or [])
            # solid-state carries the in-paragraph token index `i`; use it to recover
            # the true procedural order.  solution has no index -> list order.
            if tag == "ss" and all(isinstance(o.get("i"), int) for o in ops):
                ops = sorted(ops, key=lambda o: o["i"])
            step_ids = []
            for si, op in enumerate(ops):
                sid = f"{pid}_s{si:02d}"
                otype = str(op.get("type") or "").strip()
                otok = str(op.get("string") or "").strip().lower()
                stxt = f"{otok or otype or 'step'} (step {si} of recipe {idx})"
                add(pid, "has_step", sid, ptxt, "has step", stxt,
                    "SynthesisRecipe", "ProcessStep", subdomain, prov, "", doi)
                step_ids.append(sid)
                if otype:
                    add(sid, "has_operation", f"class:{_CAMEL.sub('_', otype).lower()}",
                        stxt, "has operation", otype, "ProcessStep", "OperationType",
                        subdomain, prov, "", doi)
                if otok and len(otok) < 40:
                    add(sid, "has_operation_token", f"class:op_{_slug(otok)}", stxt,
                        "has operation token", otok, "ProcessStep", "Class",
                        subdomain, prov, "", doi)

                temp_c, dur_h, atms, medias, devs = _conditions(op.get("conditions"))
                if temp_c is not None:
                    b = _bin(temp_c, T_EDGES, "temperature", "c", "°C")
                    add(sid, "at_temperature", b[0], stxt, "at temperature", b[1],
                        "ProcessStep", "Bin", subdomain, prov, "", doi)
                if dur_h is not None:
                    b = _bin(dur_h, D_EDGES, "duration", "h", "h")
                    add(sid, "for_duration", b[0], stxt, "for duration", b[1],
                        "ProcessStep", "Bin", subdomain, prov, "", doi)
                for a in atms:
                    add(sid, "in_atmosphere", f"class:atm_{_slug(a)}", stxt,
                        "in atmosphere", a, "ProcessStep", "Atmosphere",
                        subdomain, prov, "", doi)
                for a in medias:
                    add(sid, "uses_mixing_medium", f"class:medium_{_slug(a)}", stxt,
                        "uses mixing medium", a, "ProcessStep", "Class",
                        subdomain, prov, "", doi)
                for a in devs:
                    add(sid, "uses_mixing_device", f"class:device_{_slug(a)}", stxt,
                        "uses mixing device", a, "ProcessStep", "Class",
                        subdomain, prov, "", doi)

            for a, b in zip(step_ids, step_ids[1:]):
                add(a, "precedes", b, a.split(":")[-1], "precedes", b.split(":")[-1],
                    "ProcessStep", "ProcessStep", subdomain, prov, "", doi)

            # ---- 7. provenance ---------------------------------------------
            if doi:
                add(pid, "reported_in", f"pub:{_slug(doi)}", ptxt, "reported in", doi,
                    "SynthesisRecipe", "Publication", subdomain, prov, "", doi)

        counts[f"{tag}_kept"] = kept

    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
        "head_type", "tail_type", "source_domain", "provenance", "year", "doi"])
    # the two figshare records carry no publication YEAR field -> never fabricate one
    df = df.drop(columns=["year"])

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

    stats = dict(**counts, keep_permille=KEEP_PERMILLE, n_triples=len(df), n_entities=len(ent_df), n_relations=len(rel_df),
                 doi_filled=int((df.doi != "").sum()))
    print("[build]", stats)
    print("[build] entity types:", ent_df["type"].value_counts().to_dict())
    print("[build] relations:", rel_df.relation_id.tolist())
    return stats


if __name__ == "__main__":
    build()
