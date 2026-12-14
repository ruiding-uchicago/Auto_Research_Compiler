"""Phase 0 — reactome harvest (curated human pathway / reaction knowledge graph).

Source
------
Reactome, the open, expert-curated and peer-reviewed pathway database
(https://reactome.org).  **Release 97**, verified live at harvest time:

    $ curl -s https://reactome.org/ContentService/data/database/version
    97

and independently confirmed inside the payload itself — the BioPAX file declares
``xml:base="http://www.reactome.org/biopax/97/48887#"`` and its Reactome xrefs use
``db="Reactome Database ID Release 97"``.

Primary citation: Milacic, M. et al. "The Reactome Pathway Knowledgebase 2024."
Nucleic Acids Res 52, D672-D678 (2024).  https://doi.org/10.1093/nar/gkad1025

Files used (cached under data/raw/reactome/)
----------------------------------------------
    https://reactome.org/download/current/biopax.zip          174 MB, 15 species
        -> Homo_sapiens.owl                                   333 MB, BioPAX Level 3
    https://reactome.org/download/current/UniProt2Reactome.txt  protein -> pathway
    https://reactome.org/download/current/ChEBI2Reactome.txt     compound -> pathway
    https://reactome.org/license                              (license page, archived)

The script fetches and unpacks all of this itself (``_ensure_inputs``); the equivalent
manual commands are::

    mkdir -p data/raw/reactome && cd data/raw/reactome
    curl -sSL -O https://reactome.org/download/current/biopax.zip
    unzip -o biopax.zip Homo_sapiens.owl
    curl -sSL -O https://reactome.org/download/current/UniProt2Reactome.txt
    curl -sSL -O https://reactome.org/download/current/ChEBI2Reactome.txt
    curl -sSL -o license.html https://reactome.org/license

The extracted Homo_sapiens.owl is a pure derivative of biopax.zip and may be deleted
to keep data/raw/reactome/ small; the next run re-extracts it automatically.  The
run also HARD-FAILS if the .owl is not release 97, so a silent upstream release bump
can never be harvested under this documentation.

BioPAX Level 3 was chosen over the flat `*2Reactome` annotation tables because only
BioPAX carries the *reaction-level* structure — inputs, outputs, catalysts, regulation,
complex composition and reaction ordering.  The flat tables alone would have produced a
single-relation annotation dump, which is not what this corpus is for.

License (VERIFIED — quoted verbatim from https://reactome.org/license,
section "1. Applicable Open-Source Licenses", clause (c) Data)
-------------------------------------------------------------------------------
    "c) Data: All data in the Reactome database and files derived from that data are
    licensed under the Creative Commons Public Domain Dedication (CC0). User may copy,
    modify, and distribute these data, even for commercial purposes, without asking for
    permission. Attribution is encouraged but not required."

Note the clause explicitly covers "files derived from that data", i.e. exactly this
harvest.  Registry license string: ``CC0``.  Clause (a) (CC BY 4.0) covers *pathway
illustrations, icon library, art and branding* and clause (b) (Apache-2.0) covers
*software* — NEITHER is harvested here.  No illustration, icon or diagram is touched;
this parser reads only the BioPAX/TSV data files.

SPECIES RESTRICTION — Homo sapiens only, with evidence
-------------------------------------------------------
Reactome curates *Homo sapiens*; the other 14 species in ``biopax.zip`` are produced by
projecting the human curation through orthology.  This was verified, not assumed::

    $ grep -c "This event has been computationally inferred from an event that has
              been demonstrated in another species" Plasmodium_falciparum.owl
    1624                      # vs only 966 BiochemicalReactions in that file
    $ grep -ci "computationally inferred" Homo_sapiens.owl
    0

So every non-human event is a near-duplicate of a human event with orthologous
participants substituted.  Emitting all 15 species would inflate the KG ~10x with
structurally identical copies — the fabricated redundancy harvest conventions §5 forbids.
We therefore keep the single CURATED species.  Note the resulting KG is still not
literally single-organism: the human file contains 49 BioSources, because Reactome
curates host-pathogen biology (SARS-CoV-2, HIV-1, influenza, bacterial toxins ...)
inside the human pathway set; those pathogen proteins keep their own ``spec:`` node.

No subsampling was needed: the full curated human conversion lands well under the
~2M-triple cap (harvest conventions §6), so there is no stride, no seed and no head slice —
every curated human event in release 97 is present.

WHAT THE TRIPLES ENCODE — the reaction is the node, not an annotation target
----------------------------------------------------------------------------
All examples below are REAL rows copied out of the built parquet, not illustrations.

Pathway hierarchy and reaction ordering::

    path:r-hsa-199977 --part_of_pathway--> path:r-hsa-199991
        "ER to Golgi Anterograde Transport" is part of "Membrane Trafficking"
    rxn:r-hsa-9694656 --in_pathway-->      path:r-hsa-9694548
    rxn:r-hsa-9694656 --precedes-->        rxn:r-hsa-9696980

Reaction chemistry — DIRECTIONALITY IS PRESERVED.  Every Reactome BiochemicalReaction
declares ``conversionDirection = LEFT-TO-RIGHT`` (verified: 16,079/16,079), so the
BioPAX left/right sides are the true substrate/product sides and are emitted as two
DISTINCT relations, never collapsed.  Taking rxn:r-hsa-9694656, "Spike trimer glycoside
chains are extended"::

    rxn:r-hsa-9694656 --has_input-->       cplx:r-cov-9696901   high-mannose N-glycan-PALM-Spike trimer
    rxn:r-hsa-9694656 --has_output-->      cplx:r-cov-9697195   di-antennary N-glycan-PALM-Spike trimer
    rxn:r-hsa-9694656 --catalyzed_by-->    prot:r-hsa-964750    MGAT1
    rxn:r-hsa-9694656 --has_ec_number-->   class:ec_2.4.1.143
    rxn:r-hsa-9694656 --has_molecular_function--> class:go_0008375
    rxn:r-hsa-9694656 --has_disease-->     class:doid_0080600   (COVID-19)
    rxn:r-hsa-9694656 --has_reaction_type--> class:reaction_type_transformation

(the ``r-cov-`` stable ids in that example are SARS-CoV-2 entities curated inside the
human pathway set — see the species note above).  Regulation keeps its sign::

    rxn:... --activated_by--> ...          2,147 rows
    rxn:... --inhibited_by--> ...          1,102 rows

Physical entities are kept at INSTANCE level (a protein in the ER membrane is a
different node from the same protein in the cytosol) and are then grounded to their
shared reference molecule.  Collapsing to the reference would have destroyed exactly
the transport reactions, whose whole content is "same molecule, different compartment"::

    cplx:r-hsa-5694290 --has_component-->          prot:r-hsa-9637821   MIA2:PREB -> MIA2
    prot:r-hsa-9637821 --located_in-->             class:go_0005789
    prot:r-hsa-9637821 --has_protein_reference-->  prot:q96pc5
    prot:r-hsa-9637821 --has_modification-->       class:mod_00046
    mol:r-hsa-5694175  --has_chemical_reference--> mol:chebi_60627
    pent:...           --has_member-->             prot:...             (defined sets)
    prot:q96pc5        --in_species-->             spec:ncbitaxon_9606
    prot:q96pc5        --participates_in-->        path:r-hsa-...

That instance-level choice is what makes the 838 transport reactions readable: e.g.
"Vamp2 associated secretory vesicle to plasma membrane transport" has VAMP2, STX4 and
SNAP23 as BOTH input and output — as three distinct instance nodes differing only in
``located_in``.  Collapsing to the reference would have turned it into a no-op.

The reference-node spellings ``prot:<uniprot_acc>`` and ``mol:chebi_<n>`` are chosen to
be byte-identical to the ones `harvest_rhea.py` already emits, so Reactome and Rhea
share a molecule/protein namespace across the corpus.

Ontology / provenance layer::

    path:r-hsa-199991 --has_biological_process--> class:go_0006888
    rxn:r-hsa-8980692 --has_molecular_function--> class:go_0003924
    path:r-hsa-9678108 --has_disease-->           class:doid_0080600
    class:ec_3.6.5.4  --belongs_to_ec_class-->    class:ec_class_3_hydrolase
    rxn:r-hsa-8980692 --has_literature_reference--> pub:pubmed_25202031
    rxn:r-hsa-8980692 --has_reaction_type-->      class:reaction_type_transformation

BINNING / REIFICATION — n/a, and deliberately so
-------------------------------------------------
Reactome's public BioPAX layer carries NO continuous physical quantities: no rate
constants, no concentrations, no affinities, no temperatures.  The only numeric field
present is ``bp:stoichiometricCoefficient`` (a small integer count, not a measurement)
and a sequence coordinate for protein features.  There is therefore **nothing to bin**
(harvest conventions §3) and **no measurement event to reify** (§4) — a reaction is already a
first-class process node with its conditions expressed as typed edges, which is the
structure §4 asks for.  Stoichiometric coefficients are intentionally NOT emitted: a
coefficient is a property of the (reaction, participant) *edge*, and turning it into a
`bin:` node would either duplicate every participant edge or reify a quantity that is
not a measurement.  Sequence coordinates are likewise skipped (see "skipped" below).
This is not trajectory data, so harvest conventions §5's final-state rule is n/a.

Provenance / year / doi
-----------------------
provenance = ``reactome#<stable-id>`` of the event or entity the row came from, or
             ``reactome#uniprot2reactome:<acc>:<pathway>`` /
             ``reactome#chebi2reactome:<chebi>:<pathway>`` for the participation edges.
year       = the EARLIEST publication year among the event's own BioPAX
             PublicationXrefs, on rows whose head is that event; null elsewhere.
             Never fabricated — Reactome ships ``bp:year`` on 39,491/39,543 references.
doi        = "" on every row.  Reactome's PublicationXrefs are Pubmed ids and ISBNs
             ONLY (verified: db values are exactly {Pubmed: 39354, ISBN: 104}); there is
             no per-record DOI in the source, so none is invented.  The database's own
             DOI is recorded in registry.py as ``primary_doi`` instead.

ID-COLLISION DEFENCE
--------------------
Every node id is built from an externally unique accession — a Reactome STABLE ID
(R-HSA-...), a UniProt accession, a ChEBI/GO/DOID/MOD id, an NCBI taxid, an EC number
or a PubMed id.  No node id is ever derived by slugging a display name, so the
"BAuO3 vs BaUO3" / "Sigma+ vs Sigma-" class of silent merge cannot occur by
construction.  Two assertions enforce this at the end of the build and are printed:
  (1) INJECTIVITY  — no id absorbed two case-folded-distinct source strings;
  (2) TYPE PURITY  — no id was registered under two different entity types.
Both are hard failures, not warnings.

Run
---
    python data_pipeline/harvest_reactome.py
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "reactome")
PROC = os.path.join(DATA_ROOT, "processed", "reactome")
KG = "reactome"

OWL = os.path.join(RAW, "Homo_sapiens.owl")
RELEASE = "97"
TRIPLE_CAP = 2_000_000

BP = "{http://www.biopax.org/release/biopax-level3.owl#}"
RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
        "head_type", "tail_type", "source_domain", "provenance", "year", "doi"]

EC_TOP = {"1": "oxidoreductase", "2": "transferase", "3": "hydrolase", "4": "lyase",
          "5": "isomerase", "6": "ligase", "7": "translocase"}

# BioPAX classes resolved in pass 1 (leaf / reference records) and pass 2 (nodes+edges).
PASS1 = {"UnificationXref", "RelationshipXref", "PublicationXref",
         "CellularLocationVocabulary", "SequenceModificationVocabulary",
         "BioSource", "ModificationFeature", "PathwayStep",
         "ProteinReference", "SmallMoleculeReference", "DnaReference", "RnaReference"}
# entity class -> (id prefix, entity type)
ENTITY_CLASSES = {
    "Protein": ("prot", "Protein"),
    "Complex": ("cplx", "Complex"),
    "SmallMolecule": ("mol", "Molecule"),
    "Dna": ("gene", "Gene"),
    "Rna": ("rna", "Rna"),
    "PhysicalEntity": ("pent", "PhysicalEntity"),
}
EVENT_CLASSES = {
    "Pathway": ("path", "Pathway"),
    "BiochemicalReaction": ("rxn", "Reaction"),
    "TemplateReaction": ("rxn", "Reaction"),
    "Degradation": ("rxn", "Reaction"),
}
CONTROL_CLASSES = {"Catalysis", "Control", "TemplateReactionRegulation"}
PASS2 = set(ENTITY_CLASSES) | set(EVENT_CLASSES) | CONTROL_CLASSES

_WS = re.compile(r"\s+")


def _clean(s) -> str:
    """Collapse whitespace; tabs/newlines would corrupt entities.tsv."""
    return _WS.sub(" ", str(s if s is not None else "").strip())


def _ref(el) -> str | None:
    """The local BioPAX id a property element points at ('#Protein1' -> 'Protein1')."""
    v = el.get(RDF + "resource")
    return v[1:] if v and v.startswith("#") else None


def _stream(path: str, wanted: set[str]):
    """Yield (classname, element) for top-level BioPAX records of the wanted classes.

    The file is 333 MB, so records are cleared as soon as they are consumed and the
    root's child list is truncated, keeping parser memory flat.  Clearing must happen
    ONLY on a top-level record: `end` also fires for every property child (bp:left,
    bp:db, ...) and clearing those would wipe the rdf:resource attribute before the
    parent record's own `end` event ever reads it.  BioPAX spells classes with a
    leading capital and properties with a leading lowercase, which is the discriminator.
    """
    ctx = ET.iterparse(path, events=("start", "end"))
    _, root = next(ctx)
    for ev, el in ctx:
        if ev != "end" or not el.tag.startswith(BP):
            continue
        name = el.tag[len(BP):]
        if not name[:1].isupper():          # a property, not a record -> never clear
            continue
        if name in wanted:
            yield name, el
        el.clear()
        root.clear()


# ---------------------------------------------------------------------------
def _pass1() -> dict:
    """Collect xrefs, controlled vocabularies, entity references and pathway steps.

    BioPAX records appear in arbitrary order and reference each other by local id, so
    raw references are stored here and resolved once the pass has finished.
    """
    xref: dict[str, tuple[str, str]] = {}          # local -> (db, id)
    pub: dict[str, tuple[str, str, str]] = {}      # local -> (db, id, year)
    vocab_raw: dict[str, tuple[str, list[str]]] = {}   # local -> (term, [xref locals])
    biosrc_raw: dict[str, tuple[str, list[str]]] = {}
    modfeat_raw: dict[str, str] = {}               # local -> vocab local
    entref_raw: dict[str, tuple[str, list[str], str]] = {}  # local -> (name, xrefs, org)
    step_raw: dict[str, tuple[list[str], list[str]]] = {}   # local -> (procs, nextsteps)

    for name, el in _stream(OWL, PASS1):
        lid = el.get(RDF + "ID")
        if not lid:
            continue
        if name in ("UnificationXref", "RelationshipXref"):
            db = idv = ""
            for c in el:
                if c.tag == BP + "db":
                    db = _clean(c.text)
                elif c.tag == BP + "id":
                    idv = _clean(c.text)
            if db and idv:
                xref[lid] = (db, idv)
        elif name == "PublicationXref":
            db = idv = yr = ""
            for c in el:
                if c.tag == BP + "db":
                    db = _clean(c.text)
                elif c.tag == BP + "id":
                    idv = _clean(c.text)
                elif c.tag == BP + "year":
                    yr = _clean(c.text)
            pub[lid] = (db, idv, yr)
        elif name in ("CellularLocationVocabulary", "SequenceModificationVocabulary"):
            term, xs = "", []
            for c in el:
                if c.tag == BP + "term":
                    term = term or _clean(c.text)
                elif c.tag == BP + "xref":
                    xs.append(_ref(c))
            vocab_raw[lid] = (term, [x for x in xs if x])
        elif name == "BioSource":
            nm, xs = "", []
            for c in el:
                if c.tag == BP + "name":
                    nm = nm or _clean(c.text)
                elif c.tag == BP + "xref":
                    xs.append(_ref(c))
            biosrc_raw[lid] = (nm, [x for x in xs if x])
        elif name == "ModificationFeature":
            for c in el:
                if c.tag == BP + "modificationType":
                    r = _ref(c)
                    if r:
                        modfeat_raw[lid] = r
        elif name == "PathwayStep":
            procs, nxt = [], []
            for c in el:
                if c.tag == BP + "stepProcess":
                    procs.append(_ref(c))
                elif c.tag == BP + "nextStep":
                    nxt.append(_ref(c))
            step_raw[lid] = ([p for p in procs if p], [n for n in nxt if n])
        else:                                   # *Reference
            nm, xs, org = "", [], ""
            for c in el:
                if c.tag == BP + "name":
                    nm = nm or _clean(c.text)
                elif c.tag == BP + "xref":
                    xs.append(_ref(c))
                elif c.tag == BP + "organism":
                    org = _ref(c) or ""
            entref_raw[lid] = (nm, [x for x in xs if x], org)

    return dict(xref=xref, pub=pub, vocab_raw=vocab_raw, biosrc_raw=biosrc_raw,
                modfeat_raw=modfeat_raw, entref_raw=entref_raw, step_raw=step_raw)


# ---------------------------------------------------------------------------
def _ensure_inputs() -> None:
    """Fetch biopax.zip / the participation tables and unpack Homo_sapiens.owl.

    Everything is idempotent, so the 333 MB extracted .owl (a pure derivative of the
    174 MB zip) can safely be deleted to keep data/raw/reactome under the
    harvest conventions §1 size guidance; the next run simply re-extracts it.
    """
    os.makedirs(RAW, exist_ok=True)
    base = "https://reactome.org/download/current"
    zip_path = os.path.join(RAW, "biopax.zip")
    for fn, url in [("biopax.zip", f"{base}/biopax.zip"),
                    ("UniProt2Reactome.txt", f"{base}/UniProt2Reactome.txt"),
                    ("ChEBI2Reactome.txt", f"{base}/ChEBI2Reactome.txt"),
                    ("license.html", "https://reactome.org/license")]:
        dest = os.path.join(RAW, fn)
        if os.path.exists(dest):
            continue
        print(f"[reactome] downloading {url} -> {fn}", flush=True)
        tmp = dest + ".part"
        rc = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "1800", "-o", tmp, url],
                            capture_output=True, text=True)
        if rc.returncode != 0:
            raise RuntimeError(f"curl failed for {url}: {rc.stderr.strip()}")
        os.replace(tmp, dest)

    if not os.path.exists(OWL):
        print(f"[reactome] extracting Homo_sapiens.owl from biopax.zip", flush=True)
        with zipfile.ZipFile(zip_path) as z:
            with z.open("Homo_sapiens.owl") as src, open(OWL + ".part", "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 22)
        os.replace(OWL + ".part", OWL)

    # Guard against silently harvesting a different Reactome release than documented.
    with open(OWL, errors="replace") as fh:
        head = fh.read(2000)
    if f"/biopax/{RELEASE}/" not in head:
        raise SystemExit(
            f"Homo_sapiens.owl is not Reactome release {RELEASE} (xml:base mismatch). "
            f"Reactome has moved on; re-verify the harvest before trusting it.")


def build() -> dict:
    _ensure_inputs()

    print("[reactome] pass 1: xrefs / vocabularies / references ...", flush=True)
    p1 = _pass1()
    xref, pub = p1["xref"], p1["pub"]
    print(f"[reactome]   {len(xref):,} xrefs · {len(pub):,} publications · "
          f"{len(p1['entref_raw']):,} entity references · {len(p1['step_raw']):,} steps")

    # ---- node registry with the two mandated collision assertions ----------
    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    id_sources: dict[str, set[str]] = defaultdict(set)   # trap 1: injectivity
    id_types: dict[str, set[str]] = defaultdict(set)     # trap 2: type purity

    def node(eid: str, text: str, etype: str) -> str:
        text = _clean(text) or eid
        id_sources[eid].add(text)
        id_types[eid].add(etype)
        if eid not in ent_text:
            ent_text[eid], ent_type[eid] = text, etype
        return eid

    def xr(locals_: list[str], db: str) -> str | None:
        """First xref id of the given source database."""
        for l in locals_:
            v = xref.get(l)
            if v and v[0] == db:
                return v[1]
        return None

    def xr_all(locals_: list[str], db: str) -> list[str]:
        return [xref[l][1] for l in locals_ if l in xref and xref[l][0] == db]

    # ---- resolve controlled vocabularies -----------------------------------
    # keyed on the ontology accession, never on the slugged term
    loc_node: dict[str, str] = {}        # vocab local -> class:go_*
    for lid, (term, xs) in p1["vocab_raw"].items():
        go = xr(xs, "GENE ONTOLOGY")
        if go:
            loc_node[lid] = node(f"class:go_{go.replace('GO:', '').lower()}",
                                 term or go, "Class")
    mod_node: dict[str, str] = {}        # vocab local -> class:mod_*
    n_mod_fallback = 0
    for lid, (term, xs) in p1["vocab_raw"].items():
        if lid in loc_node:
            continue
        mod = xr(xs, "MOD")
        if mod:
            mod_node[lid] = node(f"class:mod_{mod.replace('MOD:', '').lower()}",
                                 term or mod, "Class")
        elif term:
            # 15 of 169 vocabulary terms carry no MOD accession; fall back to the term
            # but keep the local id in the node so two distinct terms cannot merge.
            n_mod_fallback += 1
            mod_node[lid] = node(f"class:mod_{lid.lower()}", term, "Class")
    feat_mod = {f: mod_node[v] for f, v in p1["modfeat_raw"].items() if v in mod_node}

    spec_node: dict[str, str] = {}
    for lid, (nm, xs) in p1["biosrc_raw"].items():
        tax = xr(xs, "NCBI Taxonomy")
        if tax:
            spec_node[lid] = node(f"spec:ncbitaxon_{tax}", nm or f"taxon {tax}", "Species")

    # ---- resolve entity references (UniProt / ChEBI / ENSEMBL) -------------
    ref_node: dict[str, str] = {}        # reference local -> prot:/mol:/gene:/rna: id
    ref_edges: list[tuple] = []
    for lid, (nm, xs, org) in p1["entref_raw"].items():
        acc = xr(xs, "UniProt")
        if acc:
            rid = node(f"prot:{acc.lower()}", nm or acc, "Protein")
        else:
            ch = xr(xs, "ChEBI")
            if ch:
                rid = node(f"mol:chebi_{ch.replace('CHEBI:', '')}", nm or ch, "Molecule")
            else:
                ens = xr(xs, "ENSEMBL")
                if not ens:
                    continue
                rid = node(f"gene:ensembl_{ens.lower()}", nm or ens, "Gene")
        ref_node[lid] = rid
        s = spec_node.get(org)
        if s:
            ref_edges.append((rid, "in_species", "in species", s,
                              f"reactome#ref:{rid.split(':', 1)[1]}", None))

    # ---- pass 2: events, entities, controls --------------------------------
    print("[reactome] pass 2: pathways / reactions / entities / regulation ...",
          flush=True)
    local2node: dict[str, str] = {}      # BioPAX local id -> final node id
    raw_edges: list[tuple] = []          # (h, rel, reltext, t, prov, year)  h/t may be local
    local_events: set[str] = set()
    local_pathways: set[str] = set()
    event_year: dict[str, int] = {}
    rxn_sides: dict[str, tuple] = {}     # reaction node -> (class, left, right, prov, yr)
    pe_ref: dict[str, str] = {}          # entity local -> reference node id
    pe_loc: dict[str, str] = {}          # entity local -> compartment node id
    n_no_stable = 0
    n_react = n_path = 0

    def add(h, rel, reltext, t, prov, year=None):
        raw_edges.append((h, rel, reltext, t, prov, year))

    for name, el in _stream(OWL, PASS2):
        lid = el.get(RDF + "ID")
        if not lid:
            continue
        disp, xs, props = "", [], defaultdict(list)
        for c in el:
            tag = c.tag[len(BP):]
            if tag == "displayName":
                disp = disp or _clean(c.text)
            elif tag == "xref":
                r = _ref(c)
                if r:
                    xs.append(r)
            elif tag in ("eCNumber", "controlType"):
                props[tag].append(_clean(c.text))
            else:
                r = _ref(c)
                if r:
                    props[tag].append(r)

        # ---- controls become edges, not nodes ----
        if name in CONTROL_CLASSES:
            ctrl = (props["controlType"] or ["ACTIVATION"])[0]
            rel, reltext = (("catalyzed_by", "catalyzed by") if name == "Catalysis"
                            else ("inhibited_by", "inhibited by") if ctrl == "INHIBITION"
                            else ("activated_by", "activated by"))
            for target in props["controlled"]:
                for who in props["controller"]:
                    add(target, rel, reltext, who, ("CTRL", target))
                # GO molecular function of the catalytic activity
                for go in xr_all(xs, "GENE ONTOLOGY"):
                    add(target, "has_molecular_function", "has molecular function",
                        node(f"class:go_{go.replace('GO:', '').lower()}", go, "Class"),
                        ("CTRL", target))
            continue

        # ---- everything else is a node, keyed on its Reactome STABLE id ----
        stable = xr(xs, "Reactome")
        if not stable:
            db_id = xr(xs, f"Reactome Database ID Release {RELEASE}")
            if not db_id:
                n_no_stable += 1
                continue
            stable = f"reactome-db-{db_id}"
        prefix, etype = (EVENT_CLASSES | ENTITY_CLASSES)[name]
        if props["memberPhysicalEntity"]:
            etype = "EntitySet"          # a BioPAX "Protein" with members is a set
        nid = node(f"{prefix}:{stable.lower()}", disp or stable, etype)
        local2node[lid] = nid
        prov = f"reactome#{stable}"

        # ---- literature: gives both the edges and the (genuine) year -------
        # Literature EDGES are emitted for events only (a pathway/reaction is what
        # Reactome cites a paper for); the year is still read off any record's own
        # references, and is never invented.
        years = []
        for l in xs:
            p = pub.get(l)
            if not p:
                continue
            db, pid, yr = p
            # Reactome writes bp:year 0 as its own "unknown" sentinel (105 rows would
            # otherwise inherit the year 0 AD).  A sentinel is not a year: drop it to
            # null rather than fabricate one.
            if yr.isdigit() and 1800 <= int(yr) <= 2100:
                years.append(int(yr))
            if name in EVENT_CLASSES and db.lower() == "pubmed" and pid:
                add(nid, "has_literature_reference", "has literature reference",
                    node(f"pub:pubmed_{pid}", f"PubMed {pid}", "Publication"), prov)
        year = min(years) if years else None
        if name in EVENT_CLASSES:
            event_year[nid] = year

        # ---- disease + GO biological process (RelationshipXrefs) -----------
        for d in xr_all(xs, "DOID"):
            add(nid, "has_disease", "has disease",
                node(f"class:doid_{d.replace('DOID:', '')}", f"DOID:{d}", "Disease"),
                prov, year)
        for go in xr_all(xs, "GENE ONTOLOGY"):
            add(nid, "has_biological_process", "has biological process",
                node(f"class:go_{go.replace('GO:', '').lower()}", go, "Class"), prov, year)

        if name in EVENT_CLASSES:
            local_events.add(lid)
        if name == "Pathway":
            local_pathways.add(lid)
            n_path += 1
            for comp in props["pathwayComponent"]:
                add(comp, "__component__", "", lid, prov, year)
            continue

        if name in EVENT_CLASSES:        # a reaction
            n_react += 1
            # Reaction class is decided AFTER the pass: telling a transport apart from a
            # chemical transformation needs each participant's reference + compartment,
            # and the participant records may not have been parsed yet.
            rxn_sides[nid] = (name, list(props["left"]), list(props["right"]), prov, year)
            # LEFT-TO-RIGHT on 100% of BiochemicalReactions -> left=input, right=output
            for side, rel, reltext in ((props["left"] + props["template"], "has_input", "has input"),
                                       (props["right"] + props["product"], "has_output", "has output")):
                for pe in side:
                    add(nid, rel, reltext, pe, prov, year)
            for ec in props["eCNumber"]:
                if ec:
                    eid = node(f"class:ec_{ec}", f"EC {ec}", "EnzymeClass")
                    add(nid, "has_ec_number", "has ec number", eid, prov, year)
                    top = ec.split(".")[0]
                    if top in EC_TOP:
                        add(eid, "belongs_to_ec_class", "belongs to ec class",
                            node(f"class:ec_class_{top}_{EC_TOP[top]}",
                                 EC_TOP[top].capitalize() + "s", "EnzymeClass"),
                            f"reactome#ec:{ec}")
            continue

        # ---- physical entity instance --------------------------------------
        for comp in props["component"]:
            add(nid, "has_component", "has component", comp, prov)
        for mem in props["memberPhysicalEntity"]:
            add(nid, "has_member", "has member", mem, prov)
        for cl in props["cellularLocation"]:
            if cl in loc_node:
                pe_loc.setdefault(lid, loc_node[cl])
                add(nid, "located_in", "located in", loc_node[cl], prov)
        for f in props["feature"]:
            if f in feat_mod:
                add(nid, "has_modification", "has modification", feat_mod[f], prov)
        for er in props["entityReference"]:
            r = ref_node.get(er)
            if r:
                pe_ref.setdefault(lid, r)
                rel = ("has_protein_reference" if r.startswith("prot:")
                       else "has_chemical_reference" if r.startswith("mol:")
                       else "has_sequence_reference")
                add(nid, rel, rel.replace("_", " "), r, prov)

    print(f"[reactome]   {n_path:,} pathways · {n_react:,} reactions · "
          f"{len(local2node):,} nodes ({n_no_stable:,} skipped: no Reactome stable id)")

    # ---- reaction class, now that participant compartments are known -------
    # transport   := some molecule (same entityReference) appears on BOTH sides in a
    #                DIFFERENT compartment -- the definition of translocation;
    # transformation := chemistry actually changes.
    n_rtype = defaultdict(int)
    for nid, (cls, left, right, prov, year) in rxn_sides.items():
        if cls == "Degradation":
            rtype = "degradation"
        elif cls == "TemplateReaction":
            rtype = "template_reaction"
        else:
            lref = {pe_ref[l]: pe_loc.get(l) for l in left if l in pe_ref}
            rref = {pe_ref[r]: pe_loc.get(r) for r in right if r in pe_ref}
            rtype = ("transport"
                     if any(k in rref and lref[k] != rref[k] for k in lref)
                     else "transformation")
        n_rtype[rtype] += 1
        add(nid, "has_reaction_type", "has reaction type",
            node(f"class:reaction_type_{rtype}", rtype.replace("_", " "), "Class"),
            prov, year)
    print("[reactome]   reaction classes: " +
          ", ".join(f"{k}={v:,}" for k, v in sorted(n_rtype.items())))

    # ---- reaction ordering from PathwayStep.nextStep -----------------------
    step_raw = p1["step_raw"]
    n_prec = 0
    for lid, (procs, nxts) in step_raw.items():
        for nx in nxts:
            for a in procs:
                for b in step_raw.get(nx, ([], []))[0]:
                    if a in local_events and b in local_events and a != b:
                        add(a, "precedes", "precedes", b, f"reactome#step:{lid}")
                        n_prec += 1

    # ---- resolve local references; split pathwayComponent by target type ---
    rows: list[tuple] = []
    n_unres = 0
    for h, rel, reltext, t, prov, year in raw_edges:
        if isinstance(prov, tuple):                     # control edge, prov deferred
            tgt = local2node.get(prov[1])
            if tgt is None:
                n_unres += 1
                continue
            prov = f"reactome#{tgt.split(':', 1)[1].upper()}"
            year = event_year.get(tgt)
        # heads/tails are either a BioPAX local id ("Protein1") or an already-final
        # node id ("class:go_0005789"); only the former needs resolving, and a local
        # that never got a stable id resolves to nothing and is dropped.
        h_id = local2node.get(h) or (h if ":" in str(h) else None)
        t_id = local2node.get(t) or (t if ":" in str(t) else None)
        if h_id is None or t_id is None:
            n_unres += 1
            continue
        if rel == "__component__":                      # pathway hierarchy vs membership
            rel, reltext = (("part_of_pathway", "part of pathway")
                            if ent_type.get(h_id) == "Pathway" else
                            ("in_pathway", "in pathway"))
        rows.append((h_id, rel, reltext, t_id, prov, year))

    # ---- entity -> pathway participation (Reactome's own curated mapping) --
    # Only TAS ("traceable author statement" = curated) human rows are used; the IEA
    # rows in this file are electronically inferred and would re-import the orthology
    # projection this harvest deliberately excludes.
    for fn, kind, prefix, etype in (("UniProt2Reactome.txt", "uniprot2reactome", "prot", "Protein"),
                                    ("ChEBI2Reactome.txt", "chebi2reactome", "mol", "Molecule")):
        path = os.path.join(RAW, fn)
        if not os.path.exists(path):
            print(f"[reactome]   WARNING missing {fn} — participates_in layer skipped")
            continue
        n = 0
        with open(path, errors="replace") as fh:
            for line in fh:
                p = line.rstrip("\n").split("\t")
                if len(p) < 6 or not p[1].startswith("R-HSA-") or p[4] != "TAS":
                    continue
                acc = p[0].strip()
                ent = (f"prot:{acc.lower()}" if prefix == "prot"
                       else f"mol:chebi_{acc}")
                pw = f"path:{p[1].lower()}"
                if ent not in ent_text or pw not in ent_text:
                    continue        # only connect nodes the BioPAX layer already has
                rows.append((ent, "participates_in", "participates in", pw,
                             f"reactome#{kind}:{acc}:{p[1]}", None))
                n += 1
        print(f"[reactome]   {fn}: {n:,} curated (TAS) participation edges")

    rows.extend((h, r, rt, t, p, y) for h, r, rt, t, p, y in ref_edges)
    print(f"[reactome]   {n_prec:,} precedes edges · {n_unres:,} edges dropped "
          f"(target had no stable id)")

    # ---- assemble ----------------------------------------------------------
    df = pd.DataFrame(
        [(h, r, t, ent_text[h], rt, ent_text[t], ent_type[h], ent_type[t], KG, p, y, "")
         for h, r, rt, t, p, y in rows if h in ent_text and t in ent_text and h != t],
        columns=COLS)
    df["year"] = df["year"].astype("Int64")
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    assert len(df) <= TRIPLE_CAP, f"{len(df):,} triples exceeds the {TRIPLE_CAP:,} cap"

    # ---- TRAP 1 + TRAP 2: collision assertions (hard failures) -------------
    used = set(df.head_id) | set(df.tail_id)
    merged = {k: sorted(v) for k, v in id_sources.items()
              if k in used and len({s.strip().lower() for s in v}) > 1}
    multi_type = {k: sorted(v) for k, v in id_types.items()
                  if k in used and len(v) > 1}
    print(f"[reactome] injectivity: {len(used):,} node ids in use; "
          f"{len(merged)} absorbed >1 case-folded-distinct source string")
    for k, v in sorted(merged.items())[:10]:
        print(f"    COLLISION {k}  <-  {v[:3]}")
    print(f"[reactome] type purity: {len(multi_type)} ids registered under >1 type")
    for k, v in sorted(multi_type.items())[:10]:
        print(f"    MULTITYPE {k}  <-  {v}")
    if merged:
        raise AssertionError(f"{len(merged)} entity ids absorbed distinct source strings")
    if multi_type:
        raise AssertionError(f"{len(multi_type)} entity ids carry two entity types")

    ents = pd.DataFrame([(e, ent_text[e], ent_type[e]) for e in sorted(used)],
                        columns=["id", "text", "type"])
    rels = (df[["relation_id", "relation_text"]].drop_duplicates()
            .sort_values("relation_id").reset_index(drop=True))

    os.makedirs(PROC, exist_ok=True)
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"\n[reactome] {len(df):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in df.relation_id.value_counts().items():
        print(f"    {r:26s} {n:>8,}  ({n / len(df):5.1%})")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:16s} {n:>8,}")
    print(f"  year present on {int(df['year'].notna().sum()):,} triples; "
          f"doi present on 0 (source has no per-record DOI)")
    return dict(n_triples=len(df), n_entities=len(ents), n_relations=len(rels),
                n_pathways=n_path, n_reactions=n_react)


if __name__ == "__main__":
    build()
