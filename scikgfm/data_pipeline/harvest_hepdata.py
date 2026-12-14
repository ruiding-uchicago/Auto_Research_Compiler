"""Phase 0 harvest -- HEPData high-energy-physics scattering data KG (id="hepdata").

Source
------
HEPData (https://www.hepdata.net), the CERN + IPPP-Durham repository of data from
published high-energy-physics papers.  Every published measurement is deposited as a
SUBMISSION (one per paper) containing many DATA TABLES; each table is one observable,
for one reaction, at one centre-of-mass energy, from one experiment.

    enumeration : INSPIRE-HEP API, q=external_system_identifiers.schema:HEPData
                  (10,821 papers; INSPIRE caps deep paging at 10,000)
    record json : https://www.hepdata.net/record/ins<inspire_id>?format=json
    table json  : https://www.hepdata.net/record/data/<recid>/<table_id>/<version>

Retrieval is done by `crawl_hepdata.py`, which caches every response under
data/raw/hepdata/ so this script runs offline and is reproducible.

WHY A CRAWLER AND NOT A BULK DOWNLOAD
-------------------------------------
HEPData's SEARCH endpoint (`/search/?format=json`) and its BULK DOWNLOAD endpoints
(`/download/submission/...`) are both behind Cloudflare and return HTTP 403 to every
programmatic client (verified with curl and with a rendering fetcher, several UAs).
The PER-RECORD JSON API is open, so the records are enumerated via INSPIRE and then
fetched individually.  This is documented here because it is the only reason this
harvest needs a crawl step at all.

License (READ from https://www.hepdata.net/terms, quoted verbatim)
------------------------------------------------------------------
    "Unless specified otherwise for selected datasets, all metadata and datasets in
     the HEPData service are made available under the terms of CC0"

Because of the "unless specified otherwise" caveat, the per-table `table_license`
field is checked for EVERY table and any table not carrying CC0 is DROPPED (counted
and reported).  In the crawled sample every table returned CC0.

Scope -- METADATA LAYER ONLY (the harvest conventions sec. 5/6)
-----------------------------------------------------
A HEPData table's `values` block is the raw measured curve (hundreds of x/y points).
Importing it would be exactly the "pure time series / raw curve" case the spec tells
us to skip, and would bury the relational structure under near-duplicate rows.  The
crawler therefore DROPS `values` before caching, and this KG encodes the table's
METADATA -- reaction, observable, collision energy, collaboration, topic -- which is
the part that is genuinely relational.  One measurement event per TABLE, never one
per data point.

KG model -- MEASUREMENT EVENTS ARE REIFIED (the harvest conventions sec. 4)
-----------------------------------------------------------------
An observable is meaningless without its reaction and its collision energy, and
baking those into relation ids (`has_sig_at_7tev`, ...) would explode the relation
vocabulary.  So the TABLE is the measurement event and the conditions hang off it:

    pub:ins1407770 --has_measurement-->          meas:hepdata_70346_t62360
    pub:ins1407770 --produced_by_collaboration--> class:atlas
    meas:...       --measures_observable-->      class:dsig_domega
    meas:...       --measures_reaction-->        rxn:pi-_p_to_pi0_n
    meas:...       --at_cm_energy_bin-->         bin:cm_energy_1_2_gev
    meas:...       --has_topic-->                class:charge_exchange

The coded reaction string ("PI- P --> PI0 N") is PARSED into structured relations,
never stored as an opaque string (this mirrors the EXFOR REACTION treatment):

    rxn:pi-_p_to_pi0_n --has_beam_particle-->   part:pi-
    rxn:pi-_p_to_pi0_n --has_target_particle--> part:p
    rxn:pi-_p_to_pi0_n --produces_particle-->   part:pi0
    rxn:pi-_p_to_pi0_n --produces_particle-->   part:n

New id prefixes declared here: `pub:` (publication), `rxn:` (reaction),
`part:` (particle).  `meas:`, `class:` and `bin:` are the spec's own.

Binning: physically meaningful, not quantiles.
    cm energy   thresholds that separate real machine regimes -- fixed-target
                (<10 GeV), SPS/ISR (10-100), LEP1/Tevatron (100-1000),
                RHIC/LHC (1-14 TeV), above-LHC.
    table size  decades of data points (a proxy for how finely the curve is sampled)

year: taken from the HEPData record's own `year` field (real, never fabricated).
doi : the table's own DOI (10.17182/hepdata...) when present, else the record DOI,
      else "".

Run:
    python -m data_pipeline.crawl_hepdata 2000   # once
    python -m data_pipeline.harvest_hepdata
"""
from __future__ import annotations

import glob
import json
import math
import os
import re

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "hepdata")
PROC = os.path.join(DATA_ROOT, "processed", "hepdata")
REC_DIR = os.path.join(RAW, "records")
TAB_DIR = os.path.join(RAW, "tables")

SOURCE_DOMAIN = "hepdata"

# ---- bin edges -------------------------------------------------------------
# centre-of-mass energy in GeV; edges chosen at real accelerator-regime boundaries
_ECM_EDGES = [0, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 14000, math.inf]
# number of data points in the table (decades)
_NPT_EDGES = [0, 5, 10, 25, 50, 100, 250, 500, 1000, math.inf]

_SLUG_RE = re.compile(r"[^a-z0-9+\-]+")


def _slug(t: str, maxlen: int = 80) -> str:
    """Lowercase slug that PRESERVES the characters that carry physics.

    `+` and `-` are charge: PI+ and PI- are different particles.
    `*` is off-shell-ness: GAMMA* (a virtual photon, exchanged in deep inelastic
    scattering) is NOT the same object as GAMMA (a real photon), so it is spelled
    out as `_star` instead of being stripped.  Dropping it silently merged the two
    -- caught by the id-injectivity assertion below, not by inspection.
    """
    s = str(t).strip().lower().replace("*", "_star")
    return _SLUG_RE.sub("_", s).strip("_")[:maxlen]


def canon_particle(s: str) -> str:
    """Canonical surface form of a particle name.

    HEPData mixes case ('p' vs 'P' for the proton) and sometimes wraps a whole
    name in parentheses ('(HADRONS)' vs 'HADRONS'); both are merged on purpose.
    `*` survives via _slug, so the virtual photon GAMMA* stays distinct from the
    real photon GAMMA.
    """
    t = re.sub(r"\s+", "", str(s)).strip().upper()
    while len(t) > 2 and t.startswith("(") and t.endswith(")"):
        inner = t[1:-1]
        if "(" in inner or ")" in inner:      # a real resonance label: leave alone
            break
        t = inner
    return t


def _num_slug(x: float) -> str:
    if x == math.inf:
        return "inf"
    return str(int(x)) if float(x).is_integer() else f"{x:g}".replace(".", "p")


def _num_txt(x: float) -> str:
    if x == math.inf:
        return "inf"
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


def _bin(prop: str, v, edges, unit: str = "", unit_txt: str = ""):
    if v is None or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= v < hi:
            bid = f"bin:{prop}_{_num_slug(lo)}_{_num_slug(hi)}"
            if unit:
                bid += f"_{unit}"
            txt = f"{_num_txt(lo)}-{_num_txt(hi)}"
            if unit_txt:
                txt += f" {unit_txt}"
            return bid, txt
    return None


# ---------------------------------------------------------------------------
# Reaction-string parsing:  "PI- P --> PI0 N"  /  "P P --> Z0 X"
# ---------------------------------------------------------------------------
def canon_reaction(s: str) -> str:
    """Canonical surface form of a reaction string.

    HEPData submitters enter these by hand, so the SAME physical reaction appears
    as 'P P --> CHARM  CHARMBAR   X', 'P P --> CHARM CHARMBAR  X' and
    'p p --> CHARGED X'.  Collapsing whitespace and upper-casing makes those one
    key, so the merge is INTENTIONAL and the id-injectivity assertion below still
    means what it says (distinct physics -> distinct id).  Without this the
    assertion trips on 243 keys -> 238 ids, which is how these were found.
    """
    return re.sub(r"\s+", " ", str(s)).strip().upper()


def _token_ok(tok: str) -> bool:
    """A particle token. Parentheses are NOT grouping here -- they are part of
    resonance names (UPSILON(1S), DELTA(1232P33)++, K*(892)0), and '/' is part of
    names like J/PSI and D/S+.  So the only things rejected are LaTeX ($f_0(980)$)
    and tokens whose parentheses do not balance, which is the signature of a name
    that got split across a space and would be mis-parsed."""
    if not tok or "$" in tok:
        return False
    # a particle name must contain at least one alphanumeric character; bare
    # punctuation ('<', '>') is layout debris and would slug to an EMPTY id
    if not any(c.isalnum() for c in tok):
        return False
    depth = 0
    for ch in tok:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def parse_reaction(s: str):
    """Return (beam, target, [products]) or None if the string is not a plain
    2-body-initial-state reaction.

    Rejected rather than mis-parsed: chained/cascade arrows
    ('P P --> tta --> a --> MU+ MU-'), LaTeX-quoted names, and unbalanced
    parentheses.  An earlier version rejected EVERY string containing '(' or '/',
    which threw away 245 of 910 perfectly good reactions because it mistook
    resonance labels for grouping -- particle names, not expressions.
    """
    if not isinstance(s, str) or "-->" not in s:
        return None
    parts = s.split("-->")
    if len(parts) != 2:                       # cascades / chained arrows: skip
        return None
    lhs, rhs = parts[0].strip(), parts[1].strip()
    if not lhs or not rhs:
        return None
    beams = lhs.split()
    prods = rhs.split()
    if not beams or not prods or len(beams) > 2 or len(prods) > 12:
        return None
    if not all(_token_ok(t) for t in beams + prods):
        return None
    beam = beams[0]
    target = beams[1] if len(beams) == 2 else ""
    return beam, target, prods


def _cmenergy_gev(vals):
    """cmenergies come as '2.867' or a range '1.804-1.805' (GeV). Return midpoint."""
    if not vals:
        return None
    v = str(vals[0]).strip()
    m = re.match(r"^(-?\d+(?:\.\d+)?)\s*-\s*(-?\d+(?:\.\d+)?)$", v)
    try:
        if m:
            return (float(m.group(1)) + float(m.group(2))) / 2.0
        return float(v)
    except ValueError:
        return None


def harvest_hepdata() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.isdir(TAB_DIR):
        raise FileNotFoundError(
            f"No crawled cache at {TAB_DIR}. Run first:\n"
            f"  python -m data_pipeline.crawl_hepdata 2000")

    rows: list[dict] = []
    ent: dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}
    # id injectivity ledgers: source-key -> minted id.  The first harvest wave
    # silently merged 239 species via numeric truncation and lost 226 molecules to
    # slugging, so every id family is checked for collisions before we write.
    ledger: dict[str, dict[str, str]] = {"pub": {}, "meas": {}, "rxn": {}, "part": {}}

    def mint(kind: str, key: str, ident: str) -> str:
        prev = ledger[kind].setdefault(key, ident)
        assert prev == ident, f"{kind} id unstable for {key!r}: {prev} vs {ident}"
        return ident

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (str(text), etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov, year, doi):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=str(h_txt), relation_text=rtxt, tail_text=str(t_txt),
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov, year=year, doi=doi))

    # ---- INSPIRE side-index: collaborations + year -------------------------
    # HEPData's own `collaborations` field is populated on only ~21% of records
    # (it is largely absent on pre-LHC papers), whereas the INSPIRE index we had
    # to build anyway carries it for 64%.  INSPIRE is therefore used as a FALLBACK
    # for the experiment attribution -- HEPData's own value always wins when it
    # is present.  Both are real recorded metadata; nothing is inferred.
    ins_meta: dict[int, dict] = {}
    ins_path = os.path.join(RAW, "inspire_index.json")
    if os.path.exists(ins_path):
        with open(ins_path) as fh:
            for r in json.load(fh):
                if r.get("inspire_id"):
                    ins_meta[int(r["inspire_id"])] = r

    # ---- index the crawled records by recid --------------------------------
    recs_by_id: dict[int, dict] = {}
    n_rec_files = n_rec_null = 0
    for f in sorted(glob.glob(os.path.join(REC_DIR, "*.json"))):
        n_rec_files += 1
        try:
            with open(f) as fh:
                d = json.load(fh)
        except Exception:
            d = None
        if not d or not d.get("recid"):
            n_rec_null += 1
            continue
        recs_by_id[int(d["recid"])] = d

    n_tab = n_tab_null = n_no_license = n_rx_ok = n_rx_skip = 0
    pubs_done: set[str] = set()

    for f in sorted(glob.glob(os.path.join(TAB_DIR, "*.json"))):
        base = os.path.basename(f)[:-5]
        try:
            recid_s, tid_s, _ver = base.split("_")
            recid, tid = int(recid_s), int(tid_s)
        except ValueError:
            continue
        try:
            with open(f) as fh:
                td = json.load(fh)
        except Exception:
            td = None
        if not td:
            n_tab_null += 1
            continue

        # ---- licence gate: honour the "unless specified otherwise" caveat ----
        lic = td.get("table_license") or {}
        lic_name = (lic.get("name") or "").strip().upper() if isinstance(lic, dict) else ""
        if lic_name and lic_name != "CC0":
            n_no_license += 1
            continue

        rec = recs_by_id.get(recid)
        if not rec:
            continue
        r = rec.get("record") or {}
        ins = r.get("inspire_id") or rec.get("recid")
        n_tab += 1

        im = ins_meta.get(int(ins)) if ins else None
        year = r.get("year") or (im or {}).get("year")
        try:
            year = int(year) if year not in (None, "", "None") else None
        except (TypeError, ValueError):
            year = None
        doi = td.get("doi") or r.get("doi") or r.get("hepdata_doi") or ""
        doi = "" if doi in (None, "None") else str(doi)
        prov = f"hepdata#{recid}/{tid}"

        pub_id = mint("pub", str(ins), f"pub:ins{ins}")
        pub_txt = (r.get("title") or f"INSPIRE {ins}")[:200]
        meas_id = mint("meas", f"{recid}/{tid}", f"meas:hepdata_{recid}_t{tid}")
        tname = td.get("name") or f"Table {tid}"
        meas_txt = f"{tname} of {pub_txt}"[:200]

        emit(pub_id, pub_txt, "Publication", "has_measurement", "has measurement",
             meas_id, meas_txt, "Measurement", prov, year, doi)

        # ---- publication-level unconditional facts (once per publication) ----
        if pub_id not in pubs_done:
            pubs_done.add(pub_id)
            collabs = r.get("collaborations") or (im or {}).get("collaborations") or []
            for c in collabs:
                if not c:
                    continue
                emit(pub_id, pub_txt, "Publication",
                     "produced_by_collaboration", "produced by collaboration",
                     f"class:{_slug(c)}", c, "Class", prov, year, doi)
            for sa in (r.get("subject_area") or []):
                if not sa:
                    continue
                emit(pub_id, pub_txt, "Publication", "in_subject_area",
                     "in subject area", f"class:{_slug(sa)}", sa, "Class",
                     prov, year, doi)

        kw = td.get("keywords") or {}

        # ---- observable ------------------------------------------------------
        for o in (kw.get("observables") or []):
            if not o:
                continue
            emit(meas_id, meas_txt, "Measurement",
                 "measures_observable", "measures observable",
                 f"class:{_slug(o)}", o, "Class", prov, year, doi)

        # ---- reaction, PARSED into structure ---------------------------------
        for rs in (kw.get("reactions") or []):
            p = parse_reaction(rs)
            if p is None:
                n_rx_skip += 1
                continue
            n_rx_ok += 1
            beam, target, prods = p
            rxn_key = canon_reaction(rs)
            rxn_id = mint("rxn", rxn_key, f"rxn:{_slug(rxn_key.replace('-->', 'to'))}")
            emit(meas_id, meas_txt, "Measurement",
                 "measures_reaction", "measures reaction",
                 rxn_id, rxn_key, "Reaction", prov, year, doi)

            beam_c = canon_particle(beam)
            bid = mint("part", beam_c, f"part:{_slug(beam_c)}")
            emit(rxn_id, rxn_key, "Reaction",
                 "has_beam_particle", "has beam particle",
                 bid, beam_c, "Particle", prov, year, doi)
            if target:
                target_c = canon_particle(target)
                tid_p = mint("part", target_c, f"part:{_slug(target_c)}")
                emit(rxn_id, rxn_key, "Reaction",
                     "has_target_particle", "has target particle",
                     tid_p, target_c, "Particle", prov, year, doi)
            for pr in prods:
                pr_c = canon_particle(pr)
                pid = mint("part", pr_c, f"part:{_slug(pr_c)}")
                emit(rxn_id, rxn_key, "Reaction",
                     "produces_particle", "produces particle",
                     pid, pr_c, "Particle", prov, year, doi)

        # ---- collision energy -> bin ----------------------------------------
        eb = _bin("cm_energy", _cmenergy_gev(kw.get("cmenergies")),
                  _ECM_EDGES, "gev", "GeV")
        if eb:
            emit(meas_id, meas_txt, "Measurement",
                 "at_cm_energy_bin", "at cm energy bin",
                 eb[0], eb[1], "Bin", prov, year, doi)

        # ---- topic phrases ---------------------------------------------------
        for ph in (kw.get("phrases") or []):
            if not ph:
                continue
            emit(meas_id, meas_txt, "Measurement", "has_topic", "has topic",
                 f"class:{_slug(ph)}", ph, "Class", prov, year, doi)

        # ---- how finely the curve was sampled -> bin -------------------------
        nb = _bin("n_data_points", td.get("size"), _NPT_EDGES)
        if nb:
            emit(meas_id, meas_txt, "Measurement",
                 "has_data_point_count_bin", "has data point count bin",
                 nb[0], nb[1], "Bin", prov, year, doi)

    # ---- id injectivity assertions -----------------------------------------
    # Distinct source keys must never collapse onto one id, in EITHER direction.
    for kind, m in ledger.items():
        ids = list(m.values())
        assert len(set(ids)) == len(set(m.keys())), (
            f"{kind}: id collision -- {len(set(m.keys()))} distinct source keys "
            f"collapsed onto {len(set(ids))} ids")
    print(f"[hepdata] id injectivity OK: " +
          ", ".join(f"{k}={len(v)}" for k, v in ledger.items()))

    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"])
    # The same fact asserted twice by ONE source record (a table listing a reaction
    # twice) is a duplicate; the same fact from DIFFERENT tables is legitimate and
    # is kept, carrying its own provenance.
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id", "provenance"])
    df = df.drop_duplicates()
    df = df[df.head_id != df.tail_id]
    df["year"] = df["year"].astype("Int64")
    assert len(df) > 0, "no triples built"
    assert len(df) <= 2_000_000, f"{len(df)} triples exceeds the 2M cap"

    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()),
                 columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[hepdata] record files={n_rec_files} (null {n_rec_null}) "
          f"tables used={n_tab} (null {n_tab_null}, non-CC0 dropped {n_no_license})")
    print(f"  reactions parsed={n_rx_ok} rejected-as-unparseable={n_rx_skip}")
    print(f"  triples={len(df)} entities={len(ent)} relations={len(rels)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_hepdata()
