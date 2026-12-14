"""Phase 0 — ord harvest (Open Reaction Database: experimental organic reactions).

New-domain enrichment for the corpus: EXPERIMENTAL organic-reaction records with
CONDITIONS and YIELDS. This is strictly richer than uspto_rxn (text-mined patent
reaction SMILES, categorical only): ORD entries are curated/deposited experiments
that carry reaction ROLE annotations (reactant / catalyst / solvent / product) plus
measured yield and set-point temperature, so we can emit relational bins for the two
continuous quantities that actually matter to a synthetic chemist.

Source
------
Open Reaction Database (ORD), https://open-reaction-database.org
    data repo:  https://github.com/open-reaction-database/ord-data  (data/**/*.pb.gz)
    LFS blobs mirrored at the Hugging Face dataset:
        https://huggingface.co/datasets/open-reaction-database/ord-data
Each data/<xx>/ord_dataset-<hex>.pb.gz is a gzip-compressed serialized
`ord_schema.proto.dataset_pb2.Dataset` (protobuf); 550 datasets, ~2M reactions.
Parsed with the official `ord-schema` protobuf definitions (pip install ord-schema).

License (verified 2026-07-22 from the ord-data repo LICENSE file)
----------------------------------------------------------------
    "Attribution-ShareAlike 4.0 International"  ==  CC-BY-SA-4.0
CC-BY-SA is a SHARE-ALIKE / viral licence (harvest conventions §6): redistribution of
derived data is PERMITTED but the derived KG inherits the ShareAlike obligation,
so it must ship as a SEPARATE LAYER and the registry entry carries
share_alike=True, separate_layer=True.

Download (raw ~1 GB > 500 MB, so it is NOT committed; reproduce with)
---------------------------------------------------------------------
    # enumerate paths from the GitHub tree, then fetch each LFS blob from the HF mirror:
    BASE=https://huggingface.co/datasets/open-reaction-database/ord-data/resolve/main/
    for p in $(gh api repos/open-reaction-database/ord-data/git/trees/main?recursive=1 \
                 --jq '.tree[].path | select(endswith(".pb.gz"))'); do
        curl -sL -o data/raw/ord/$(basename $p) "$BASE$p"
    done

SIZE CAP -> REACTION-LEVEL DETERMINISTIC SUBSAMPLE (harvest conventions §6)
--------------------------------------------------------------------
A faithful conversion of all ~2M reactions is well over the ~2M per-KG triple cap.
We do NOT take a head slice (that would bias toward whichever dataset sorts first).
We keep a uniform random subset of REACTIONS by a keyed hash of the reaction id and
emit each kept reaction's COMPLETE record (all reactant/catalyst/solvent/product
edges + its yield/temperature bins):

    keep reaction  <=>  blake2b(reaction_id, key="ord")[:8] % 10**9 < KEEP_FRACTION*10**9

Same input -> same subset on any machine, independent of file/row order. finalize()
applies the 2M cap as a final deterministic safety net.

SCHEMA (the six relations mandated for this KG)
-----------------------------------------------
    rxn:<ord_reaction_id>  --has_reactant-->      mol:<canonical_smiles>   (role REACTANT)
    rxn:<...>              --uses_catalyst-->      mol:<canonical_smiles>   (role CATALYST)
    rxn:<...>              --has_solvent-->        mol:<canonical_smiles>   (role SOLVENT)
    rxn:<...>              --gives_product-->      mol:<canonical_smiles>   (outcome products)
    rxn:<...>              --has_yield_bin-->      bin:yield_pct_<lo>_<hi>
    rxn:<...>              --at_temperature_bin--> bin:temperature_c_<lo>_<hi>

mol: ids REUSE the corpus convention of the SMILES string itself as the id body
(cf. deep4chem / uspto_rxn), here RDKit-canonical so the same molecule appearing as a
reactant in one reaction and a product in another maps to a single node. SMILES that
RDKit cannot parse fall back to the raw string (coverage kept, never dropped).

CONTINUOUS VALUES -> QUARTILE BINS (harvest conventions §3)
---------------------------------------------------
Yield (%) and set-point temperature (converted to Celsius) are binned into QUARTILES
computed over the kept-reaction distribution (edges = 25/50/75th percentiles, open-ended
at both extremes => 4 bins each). The reaction node is itself the reified measurement
event, so no extra meas: node is needed (harvest conventions §4): the mandated schema attaches
the bins directly to the reaction. Per reaction we take the MAX product yield (the main
product) and the single conditions set-point temperature.

Run
---
    python data_pipeline/harvest_ord.py
"""
from __future__ import annotations

import glob
import gzip
import hashlib
import os

import numpy as np
from rdkit import Chem, RDLogger

from kg_common import EntityTable, clean_text, finalize, bin_value, BIN_LABEL, bin_text

from ord_schema.proto import dataset_pb2, reaction_pb2

RDLogger.DisableLog("rdApp.*")

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "ord")
PROC = os.path.join(DATA_ROOT, "processed", "ord")
KG = "ord"

Role = reaction_pb2.ReactionRole.ReactionRoleType

# Measured over a full counting pass of all 550 datasets (see report): the complete
# conversion is 15,556,545 candidate triples over 2,428,291 reactions (6.41 triples/rxn).
# 0.125 keeps ~1.945M triples -- just under the 2M per-KG cap, so finalize()'s triple-level
# subsample never fires and every kept reaction retains its COMPLETE record (all
# reactant/catalyst/solvent/product edges + yield/temperature bins). Reaction-keyed hash
# => the subset is identical on any machine, independent of file/row order.
KEEP_FRACTION = 0.125
HASH_KEY = b"ord"

_canon_cache: dict[str, str | None] = {}


def keep_reaction(rxn_id: str) -> bool:
    h = hashlib.blake2b(rxn_id.encode(), key=HASH_KEY, digest_size=8).digest()
    return int.from_bytes(h, "big") % 1_000_000_000 < int(KEEP_FRACTION * 1_000_000_000)


def smiles_of(idents) -> str | None:
    for i in idents:
        if i.type == i.SMILES and i.value:
            return i.value
    return None


def canon(smi: str) -> str | None:
    if smi in _canon_cache:
        return _canon_cache[smi]
    out = None
    m = Chem.MolFromSmiles(smi, sanitize=True)
    if m is not None:
        try:
            out = Chem.MolToSmiles(m)
        except Exception:
            out = None
    if not out:
        out = smi.split()[0].strip() if smi.strip() else None   # drop CXSMILES ext block
    if out is not None and (not out or any(c in out for c in "\t\n\r ")):
        out = out.replace(" ", "").replace("\t", "").replace("\n", "").replace("\r", "") or None
    _canon_cache[smi] = out
    return out


def temp_celsius(conditions) -> float | None:
    """Set-point temperature in Celsius, or None if no known-unit set-point."""
    sp = conditions.temperature.setpoint
    u = sp.units
    if u == 0:                      # UNSPECIFIED -> value carries no meaning
        return None
    v = sp.value
    if u == reaction_pb2.Temperature.CELSIUS:
        return v
    if u == reaction_pb2.Temperature.KELVIN:
        return v - 273.15
    if u == reaction_pb2.Temperature.FAHRENHEIT:
        return (v - 32.0) * 5.0 / 9.0
    return None


def iter_reactions():
    files = sorted(glob.glob(os.path.join(RAW, "*.pb.gz")))
    if not files:
        raise SystemExit(f"no ORD .pb.gz files in {RAW} — run the download first (see docstring)")
    for fp in files:
        try:
            ds = dataset_pb2.Dataset()
            ds.ParseFromString(gzip.open(fp, "rb").read())
        except Exception as e:
            print(f"  PARSEFAIL {os.path.basename(fp)}: {e}")
            continue
        for r in ds.reactions:
            yield r


def reaction_fields(r):
    """(rxn_id, reactants, catalysts, solvents, products, yield_pct, temp_c) for a kept reaction.

    Molecule lists are canonical-SMILES (deduped within their role). yield/temp may be None.
    """
    reactants, catalysts, solvents, products = set(), set(), set(), set()
    for _k, inp in r.inputs.items():
        for comp in inp.components:
            s = smiles_of(comp.identifiers)
            if not s:
                continue
            c = canon(s)
            if not c:
                continue
            role = comp.reaction_role
            if role == Role.REACTANT:
                reactants.add(c)
            elif role == Role.CATALYST:
                catalysts.add(c)
            elif role == Role.SOLVENT:
                solvents.add(c)
    ymax = None
    for oc in r.outcomes:
        for p in oc.products:
            s = smiles_of(p.identifiers)
            if s:
                c = canon(s)
                if c:
                    products.add(c)
            for m in p.measurements:
                if m.type == m.YIELD and m.HasField("percentage"):
                    v = m.percentage.value
                    ymax = v if ymax is None else max(ymax, v)
    if ymax is not None and (ymax < 0 or ymax > 1000):   # guard corrupt yields
        ymax = None
    tc = temp_celsius(r.conditions)
    if tc is not None and (tc < -273.15 or tc > 1000):
        tc = None
    return reactants, catalysts, solvents, products, ymax, tc


def quartile_edges(vals: list[float]) -> list[float]:
    a = np.asarray(vals, dtype=float)
    q = np.quantile(a, [0.25, 0.50, 0.75])
    # collapse ties so bins are strictly increasing (degenerate distributions)
    edges = []
    for x in q:
        x = float(round(x, 3))
        if not edges or x > edges[-1]:
            edges.append(x)
    return edges


def build() -> dict:
    # ---- pass 1: collect yield/temp of kept reactions for quartile edges ----
    yields, temps = [], []
    n_seen = n_kept = 0
    for r in iter_reactions():
        rid = r.reaction_id
        if not rid:
            continue
        n_seen += 1
        if not keep_reaction("rxn:" + rid):
            continue
        n_kept += 1
        _, _, _, _, y, tc = reaction_fields(r)
        if y is not None:
            yields.append(y)
        if tc is not None:
            temps.append(tc)
        if n_seen % 200_000 == 0:
            print(f"  pass1 scanned {n_seen:,} / kept {n_kept:,}")
    y_edges = quartile_edges(yields)
    t_edges = quartile_edges(temps)
    print(f"[bins] yield quartile edges (%): {y_edges}  (n={len(yields):,})")
    print(f"[bins] temperature quartile edges (C): {t_edges}  (n={len(temps):,})")

    # ---- pass 2: emit triples ----
    ents = EntityTable()
    rows: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def add(h, r_, t, ht, rt, tt, hty, tty, prov):
        if h == t or (h, r_, t) in seen:
            return
        seen.add((h, r_, t))
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(head_id=h, relation_id=r_, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty, tail_type=tty,
                         source_domain=KG, provenance=prov, doi=""))

    def yield_bin(y):
        lo, hi = bin_value(y, y_edges)
        return "bin:yield_pct_" + BIN_LABEL(lo, hi), bin_text(lo, hi, "%")

    def temp_bin(tc):
        lo, hi = bin_value(tc, t_edges)
        return "bin:temperature_c_" + BIN_LABEL(lo, hi), bin_text(lo, hi, "C")

    n_emit = n_yield = n_temp = 0
    for r in iter_reactions():
        rid = r.reaction_id
        if not rid or not keep_reaction("rxn:" + rid):
            continue
        reactants, catalysts, solvents, products, y, tc = reaction_fields(r)
        rxn_id = "rxn:" + rid
        rxn_text = clean_text(rid)
        prov = f"ord#{rid}"
        for c in sorted(reactants):
            add(rxn_id, "has_reactant", "mol:" + c, rxn_text, "has reactant", c,
                "Reaction", "Molecule", prov)
        for c in sorted(catalysts):
            add(rxn_id, "uses_catalyst", "mol:" + c, rxn_text, "uses catalyst", c,
                "Reaction", "Molecule", prov)
        for c in sorted(solvents):
            add(rxn_id, "has_solvent", "mol:" + c, rxn_text, "has solvent", c,
                "Reaction", "Molecule", prov)
        for c in sorted(products):
            add(rxn_id, "gives_product", "mol:" + c, rxn_text, "gives product", c,
                "Reaction", "Molecule", prov)
        if y is not None and y_edges:
            bid, btxt = yield_bin(y)
            add(rxn_id, "has_yield_bin", bid, rxn_text, "has yield bin", btxt,
                "Reaction", "Bin", prov)
            n_yield += 1
        if tc is not None and t_edges:
            bid, btxt = temp_bin(tc)
            add(rxn_id, "at_temperature_bin", bid, rxn_text, "at temperature bin", btxt,
                "Reaction", "Bin", prov)
            n_temp += 1
        n_emit += 1
        if n_emit % 200_000 == 0:
            print(f"  pass2 emitted-rxns {n_emit:,} / triples {len(rows):,}")

    return finalize(rows, ents, PROC, KG, with_year=False, extra=dict(
        n_reactions_in_source=n_seen, n_reactions_kept=n_kept,
        keep_fraction=KEEP_FRACTION, n_yield_edges=y_edges, n_temp_edges=t_edges,
        n_reactions_with_yield=n_yield, n_reactions_with_temp=n_temp,
        n_unique_molecules=sum(1 for v in _canon_cache.values() if v)))


if __name__ == "__main__":
    build()
