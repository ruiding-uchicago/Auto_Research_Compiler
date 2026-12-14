"""Phase 0 -- Paleobiology Database (PBDB) harvest (fossil occurrences).

Source
------
API      : https://paleobiodb.org/data1.2/  (public, no key, no registration)
Endpoint : /occs/list.csv?base_name=<clade>&show=class,strat,loc
Landing  : https://paleobiodb.org
Citation : Peters, S.E. & McClennen, M. (2016) "The Paleobiology Database
           application programming interface", Paleobiology 42(1):1-7.
           doi:10.1017/pab.2015.39
Scale    : ~1.6M fossil occurrences total; this KG keeps clade Chordata.

License (VERIFIED)
------------------
PBDB direct-API released records are CC-BY-4.0. The site's data-use policy
(paleobiodb.org, "How to use PBDB data") states downloaded/API data are made
available under Creative Commons Attribution (CC-BY-4.0). We do NOT use the
non-commercial VertNet mirror.

What the triples encode (categorical; no binning, no reification needed)
-----------------------------------------------------------------------
  occ  --identified_as-->         taxon:<accepted_no or name-slug>
  occ  --from_collection-->       coll:<collection_no>
  occ  --in_formation-->          formation:<slug>            (when present)
  coll --in_geologic_interval-->  class:interval/<early_interval slug>
  coll --in_country-->            class:country/<cc slug>

Occurrence attributes (taxon, collection, formation) are per-occurrence; the
interval and country are collection-level properties, emitted once per
collection (deduped). PBDB occurrences are already categorical -- there are no
continuous values to bin and no condition-dependent measurements to reify.

Size cap
--------
Clade Chordata = 313,254 occurrences -> ~964k triples, under the ~2M per-KG
cap, so the clade is kept in FULL (no subsampling). Cap rule logged below:
"kept clade=Chordata (all occurrences); <=2,000,000 triples".

IDs
---
  occ:<occurrence_no>
  taxon:<accepted_no>            (falls back to name slug when accepted_no blank)
  coll:<collection_no>
  formation:<formation slug>
  class:interval/<early_interval slug>
  class:country/<cc slug>

Provenance / year / doi
-----------------------
provenance = "pbdb#occ/<occurrence_no>" for occurrence edges,
             "pbdb#coll/<collection_no>" for collection edges.
year/doi   = not carried (PBDB occurrence records reference bibliographic
             reference_no, not a per-record year/DOI). Columns omitted -- the
             10 required columns are all present.

Additive contract: writes only under data/{raw,processed}/pbdb/.

Run:
    python -m data_pipeline.harvest_pbdb
"""
from __future__ import annotations

import os
import re
import urllib.request

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "pbdb")
PROC = os.path.join(DATA_ROOT, "processed", "pbdb")

CLADE = "Chordata"
API = ("https://paleobiodb.org/data1.2/occs/list.csv"
       f"?base_name={CLADE}&show=class,strat,loc")
CSV = os.path.join(RAW, "occs_chordata.csv")

SOURCE_DOMAIN = "pbdb"
TRIPLE_CAP = 2_000_000

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance"]

# ISO-3166 alpha-2 -> country name; PBDB also uses O1..O7 for ocean basins.
CC = {
    "AE": "United Arab Emirates", "AF": "Afghanistan", "AG": "Antigua and Barbuda",
    "AI": "Anguilla", "AM": "Armenia", "AO": "Angola", "AQ": "Antarctica",
    "AR": "Argentina", "AS": "American Samoa", "AT": "Austria", "AU": "Australia",
    "AW": "Aruba", "AX": "Aland Islands", "AZ": "Azerbaijan",
    "BA": "Bosnia and Herzegovina", "BB": "Barbados", "BD": "Bangladesh",
    "BE": "Belgium", "BG": "Bulgaria", "BL": "Saint Barthelemy", "BM": "Bermuda",
    "BN": "Brunei", "BO": "Bolivia", "BQ": "Bonaire", "BR": "Brazil",
    "BS": "Bahamas", "BY": "Belarus", "BZ": "Belize", "CA": "Canada",
    "CD": "Democratic Republic of the Congo", "CF": "Central African Republic",
    "CG": "Republic of the Congo", "CH": "Switzerland", "CI": "Cote d'Ivoire",
    "CK": "Cook Islands", "CL": "Chile", "CM": "Cameroon", "CN": "China",
    "CO": "Colombia", "CR": "Costa Rica", "CU": "Cuba", "CV": "Cape Verde",
    "CW": "Curacao", "CY": "Cyprus", "CZ": "Czech Republic", "DE": "Germany",
    "DJ": "Djibouti", "DK": "Denmark", "DO": "Dominican Republic", "DZ": "Algeria",
    "EC": "Ecuador", "EE": "Estonia", "EG": "Egypt", "EH": "Western Sahara",
    "ER": "Eritrea", "ES": "Spain", "ET": "Ethiopia", "FA": "Falkland Islands",
    "FI": "Finland", "FJ": "Fiji", "FM": "Micronesia", "FO": "Faroe Islands",
    "FR": "France", "GA": "Gabon", "GD": "Grenada", "GE": "Georgia",
    "GI": "Gibraltar", "GL": "Greenland", "GP": "Guadeloupe",
    "GQ": "Equatorial Guinea", "GR": "Greece", "GT": "Guatemala", "GU": "Guam",
    "GY": "Guyana", "HK": "Hong Kong", "HN": "Honduras", "HR": "Croatia",
    "HT": "Haiti", "HU": "Hungary", "ID": "Indonesia", "IE": "Ireland",
    "IL": "Israel", "IM": "Isle of Man", "IN": "India", "IQ": "Iraq", "IR": "Iran",
    "IS": "Iceland", "IT": "Italy", "JE": "Jersey", "JM": "Jamaica", "JO": "Jordan",
    "JP": "Japan", "KE": "Kenya", "KG": "Kyrgyzstan", "KH": "Cambodia",
    "KN": "Saint Kitts and Nevis", "KP": "North Korea", "KR": "South Korea",
    "KY": "Cayman Islands", "KZ": "Kazakhstan", "LA": "Laos", "LB": "Lebanon",
    "LK": "Sri Lanka", "LR": "Liberia", "LS": "Lesotho", "LT": "Lithuania",
    "LU": "Luxembourg", "LV": "Latvia", "LY": "Libya", "MA": "Morocco",
    "MC": "Monaco", "MD": "Moldova", "MG": "Madagascar", "MH": "Marshall Islands",
    "MK": "North Macedonia", "ML": "Mali", "MM": "Myanmar", "MN": "Mongolia",
    "MP": "Northern Mariana Islands", "MQ": "Martinique", "MS": "Montserrat",
    "MT": "Malta", "MU": "Mauritius", "MV": "Maldives", "MW": "Malawi",
    "MX": "Mexico", "MY": "Malaysia", "MZ": "Mozambique", "NA": "Namibia",
    "NC": "New Caledonia", "NE": "Niger", "NF": "Norfolk Island", "NG": "Nigeria",
    "NI": "Nicaragua", "NL": "Netherlands", "NO": "Norway", "NP": "Nepal",
    "NR": "Nauru", "NU": "Niue", "NZ": "New Zealand", "OM": "Oman",
    "O1": "North Atlantic Ocean", "O2": "South Atlantic Ocean",
    "O3": "North Pacific Ocean", "O4": "South Pacific Ocean",
    "O5": "Indian Ocean", "O6": "Arctic Ocean", "O7": "Southern Ocean",
    "PA": "Panama", "PE": "Peru", "PF": "French Polynesia", "PG": "Papua New Guinea",
    "PH": "Philippines", "PK": "Pakistan", "PL": "Poland", "PN": "Pitcairn Islands",
    "PR": "Puerto Rico", "PS": "Palestine", "PT": "Portugal", "PW": "Palau",
    "PY": "Paraguay", "QA": "Qatar", "RE": "Reunion", "RO": "Romania",
    "RS": "Serbia", "RU": "Russia", "RW": "Rwanda", "SA": "Saudi Arabia",
    "SB": "Solomon Islands", "SC": "Seychelles", "SD": "Sudan", "SE": "Sweden",
    "SH": "Saint Helena", "SI": "Slovenia", "SJ": "Svalbard and Jan Mayen",
    "SK": "Slovakia", "SM": "San Marino", "SN": "Senegal", "SO": "Somalia",
    "SR": "Suriname", "ST": "Sao Tome and Principe", "SV": "El Salvador",
    "SY": "Syria", "SZ": "Eswatini", "TC": "Turks and Caicos Islands",
    "TD": "Chad", "TF": "French Southern Territories", "TG": "Togo",
    "TH": "Thailand", "TJ": "Tajikistan", "TL": "Timor-Leste",
    "TM": "Turkmenistan", "TN": "Tunisia", "TO": "Tonga",
    "TR": "Turkey", "TT": "Trinidad and Tobago", "TW": "Taiwan", "TZ": "Tanzania",
    "UA": "Ukraine", "UG": "Uganda", "UK": "United Kingdom",
    "UM": "United States Minor Outlying Islands", "US": "United States",
    "UY": "Uruguay", "UZ": "Uzbekistan", "VA": "Vatican City",
    "VC": "Saint Vincent and the Grenadines", "VE": "Venezuela",
    "VG": "British Virgin Islands", "VI": "United States Virgin Islands",
    "VN": "Vietnam", "VU": "Vanuatu", "WF": "Wallis and Futuna", "YE": "Yemen",
    "ZA": "South Africa", "ZM": "Zambia", "ZW": "Zimbabwe",
}

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.]+")


def _clean(s) -> str:
    return _WS.sub(" ", str(s or "").strip())


def _slug(s) -> str:
    s = _WS.sub("_", _clean(s).lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _ensure_raw() -> None:
    os.makedirs(RAW, exist_ok=True)
    if not os.path.exists(CSV):
        print(f"[pbdb] downloading {API}")
        urllib.request.urlretrieve(API, CSV)
    assert os.path.exists(CSV), "occurrence CSV missing after download"


def harvest_pbdb() -> pd.DataFrame:
    _ensure_raw()
    df = pd.read_csv(CSV, dtype=str, keep_default_na=False, low_memory=False)
    assert len(df) > 0, "occurrence CSV is empty"
    df = df.sort_values("occurrence_no", kind="mergesort").reset_index(drop=True)
    print(f"[pbdb] loaded {len(df):,} occurrences (clade={CLADE})")
    print(f"[pbdb] cap rule: kept clade={CLADE} (all occurrences); "
          f"<= {TRIPLE_CAP:,} triples")

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}
    rows: list[tuple] = []

    def node(eid: str, text: str, etype: str) -> str:
        if eid not in ent_text:
            ent_text[eid] = _clean(text) or eid
            ent_type[eid] = etype
        return eid

    def add(h, r, t, rtx, ht, tt, prov):
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, ent_text[h], rtx, ent_text[t], ht, tt,
                     SOURCE_DOMAIN, prov))

    seen_coll_interval: set[str] = set()
    seen_coll_country: set[str] = set()

    for rec in df.itertuples(index=False):
        occ_no = _clean(rec.occurrence_no)
        if not occ_no:
            continue
        oid = node(f"occ:{occ_no}",
                   _clean(rec.identified_name) or f"occurrence {occ_no}",
                   "Occurrence")
        prov_o = f"pbdb#occ/{occ_no}"

        # identified_as -> taxon
        acc_no = _clean(rec.accepted_no)
        acc_name = _clean(rec.accepted_name)
        if acc_no:
            tid = node(f"taxon:{acc_no}", acc_name or f"taxon {acc_no}", "Taxon")
            add(oid, "identified_as", tid, "identified as",
                "Occurrence", "Taxon", prov_o)
        elif acc_name:
            tid = node(f"taxon:{_slug(acc_name)}", acc_name, "Taxon")
            add(oid, "identified_as", tid, "identified as",
                "Occurrence", "Taxon", prov_o)

        # from_collection -> collection
        coll_no = _clean(rec.collection_no)
        cid = None
        if coll_no:
            cid = node(f"coll:{coll_no}", f"collection {coll_no}", "Collection")
            add(oid, "from_collection", cid, "from collection",
                "Occurrence", "Collection", prov_o)

        # in_formation -> formation (occurrence level)
        form = _clean(rec.formation)
        if form and _slug(form):
            fid = node(f"formation:{_slug(form)}", f"{form} Formation", "Formation")
            add(oid, "in_formation", fid, "in formation",
                "Occurrence", "Formation", prov_o)

        # collection-level: interval and country (emit once per collection)
        if cid:
            prov_c = f"pbdb#coll/{coll_no}"
            intv = _clean(rec.early_interval)
            if intv and _slug(intv) and coll_no not in seen_coll_interval:
                seen_coll_interval.add(coll_no)
                iid = node(f"class:interval/{_slug(intv)}", intv, "Class")
                add(cid, "in_geologic_interval", iid, "in geologic interval",
                    "Collection", "Class", prov_c)
            cc = _clean(rec.cc).upper()
            if cc and coll_no not in seen_coll_country:
                seen_coll_country.add(coll_no)
                name = CC.get(cc, cc)
                kid = node(f"class:country/{_slug(cc)}", name, "Class")
                add(cid, "in_country", kid, "in country",
                    "Collection", "Class", prov_c)

    triples = pd.DataFrame(rows, columns=COLS)
    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates().reset_index(drop=True)
    assert len(triples) <= TRIPLE_CAP, f"exceeds cap: {len(triples):,}"

    used = set(triples.head_id) | set(triples.tail_id)
    ents = pd.DataFrame([(e, ent_text[e], ent_type[e]) for e in sorted(used)],
                        columns=["id", "text", "type"])
    rels = pd.DataFrame(sorted(rel_text.items()),
                        columns=["relation_id", "relation_text"])
    rels = rels[rels.relation_id.isin(set(triples.relation_id))].reset_index(drop=True)

    os.makedirs(PROC, exist_ok=True)
    triples.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[pbdb] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:24s} {n:,}")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:12s} {n:,}")
    return triples


if __name__ == "__main__":
    harvest_pbdb()
