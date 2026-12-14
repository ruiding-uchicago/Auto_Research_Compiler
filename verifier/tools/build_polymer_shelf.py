#!/usr/bin/env python3
"""Build `workers/_polymer_library_bulk.tsv` from the query_polymers cache.

The lane had shelves for molecules, 2-D sheets, MOFs, zeolites and inorganic crystals, and
no shelf at all for polymers -- a polymer could only enter a run as a hand-declared
parameter of one specific system. This writes the missing shelf.

The source is a directory of 296 per-polymer JSON files, one per query, each with the same
`data` block (structure / thermal / physical / mechanical / electrical / solubility /
molecular weight / processing) plus, for most of them, a `monomer_descriptors.key_25`
record of PubChem-style descriptors for the repeat unit. Nothing here computes anything:
every column is copied out of the source, and a value the source leaves `null` is left
empty rather than guessed.

CODES ARE STABLE
----------------
A code is assigned by position in the sorted list of cache file STEMS, which is a property
of the source directory and not of the order this script happened to walk it. The stem is
written into the row as `slug`, so a rebuild that adds new polymers can keep every existing
code by looking the slug up first (`--keep`, the default when the shelf already exists).
Studies cite polymers by number, so a code never moves.

    python3 tools/build_polymer_shelf.py                 # rebuild, keeping existing codes
    python3 tools/build_polymer_shelf.py --renumber      # allocate from scratch (unsafe
                                                         # once anything cites a code)
"""

from __future__ import annotations

import argparse
import datetime as _dt
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
WORKERS = os.path.join(LANE, "workers")
SHELF = os.path.join(WORKERS, "_polymer_library_bulk.tsv")

DEFAULT_CACHE = os.environ.get("PHYSROUTE_POLYMER_RECORD_DIR", "query_polymers/cache")

# (column, where it lives in the source `data` block). `None` means this script fills it.
COLUMNS = [
    ("code", None),
    ("name", ("structure", "polymer_name")),
    ("slug", None),
    ("repeat_unit_smiles", ("structure", "repeat_unit_smiles")),
    ("iupac_name", ("structure", "iupac_name")),
    ("cas_number", ("structure", "cas_number")),
    ("abbreviations", ("structure", "common_abbreviations")),
    ("polymerization_method", ("processing", "polymerization_method")),
    ("Tg_C", ("thermal_properties", "Tg_C")),
    ("Tm_C", ("thermal_properties", "Tm_C")),
    ("Td_C", ("thermal_properties", "Td_C")),
    ("density_g_cm3", ("physical_properties", "density_g_cm3")),
    ("molar_mass_repeat_g_mol", ("physical_properties", "molar_mass_repeat_g_mol")),
    ("refractive_index", ("physical_properties", "refractive_index")),
    ("youngs_modulus_GPa", ("mechanical_properties", "youngs_modulus_GPa")),
    ("tensile_strength_MPa", ("mechanical_properties", "tensile_strength_MPa")),
    ("dielectric_constant", ("electrical_properties", "dielectric_constant")),
    ("dielectric_loss", ("electrical_properties", "dielectric_loss")),
    ("delta_total_MPa", ("solubility_parameters", "delta_total_MPa")),
    ("delta_d_MPa", ("solubility_parameters", "delta_d_MPa")),
    ("delta_p_MPa", ("solubility_parameters", "delta_p_MPa")),
    ("delta_h_MPa", ("solubility_parameters", "delta_h_MPa")),
    ("Mn", ("molecular_weight", "Mn")),
    ("Mw", ("molecular_weight", "Mw")),
    ("PDI", ("molecular_weight", "PDI")),
    ("monomer_smiles", None),
    ("monomer_MolecularWeight", None),
    ("monomer_HeavyAtomCount", None),
    ("monomer_TPSA", None),
    ("monomer_XLogP", None),
    ("monomer_Charge", None),
    ("monomer_HBondDonorCount", None),
    ("monomer_HBondAcceptorCount", None),
    ("monomer_RotatableBondCount", None),
    ("monomer_Complexity", None),
    ("monomer_aromatic_rings", None),
    ("monomer_Volume3D", None),
    ("data_completeness", None),
    ("last_updated", None),
    ("n_sources", None),
]
FIELDS = tuple(name for name, _ in COLUMNS)

# The `key_25` keys copied across, in the order they appear in COLUMNS above.
KEY25 = [name[len("monomer_"):] for name, _ in COLUMNS
         if name.startswith("monomer_") and name != "monomer_smiles"]


def _clean(value) -> str:
    """One source value as one TSV cell. Missing stays missing."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (list, tuple)):
        parts = [_clean(item) for item in value]
        return "; ".join(part for part in parts if part)
    if isinstance(value, dict):
        return ""
    text = str(value).strip()
    if text.lower() in ("null", "n/a", "na", "none", "unknown", "-", "?"):
        return ""
    # Tabs and newlines would break the row; nothing in this source needs them.
    return " ".join(text.split())


def _read(path: str) -> dict | None:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            record = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict) or not isinstance(record.get("data"), dict):
        return None
    return record


def _row(slug: str, record: dict) -> dict | None:
    """One shelf row, or None if the entry is not usable as a shelf entry."""
    data = record["data"]
    structure = data.get("structure") or {}
    name = _clean(structure.get("polymer_name")) or _clean(slug.replace("_", " "))
    if not name:
        return None
    smiles = _clean(structure.get("repeat_unit_smiles"))
    if not smiles:
        return None                      # no repeat unit: nothing to look a polymer up by
    row = {"name": name, "slug": slug, "repeat_unit_smiles": smiles}
    for column, where in COLUMNS:
        if where is None:
            continue
        block = data.get(where[0]) or {}
        row[column] = _clean(block.get(where[1]))
    monomer = data.get("monomer_descriptors") or {}
    row["monomer_smiles"] = _clean(monomer.get("smiles"))
    key25 = monomer.get("key_25") or {}
    for key in KEY25:
        row["monomer_" + key] = _clean(key25.get(key))
    metadata = record.get("metadata") or {}
    row["data_completeness"] = _clean(metadata.get("data_completeness"))
    row["last_updated"] = _clean(metadata.get("last_updated")
                                 or (record.get("query") or {}).get("timestamp"))
    sources = record.get("sources") or []
    row["n_sources"] = str(len(sources)) if isinstance(sources, list) else ""
    return row


def _completeness(row: dict) -> float:
    try:
        return float(row.get("data_completeness") or 0.0)
    except ValueError:
        return 0.0


def _existing_codes(path: str) -> dict[str, int]:
    """slug -> code from the shelf already on disk, so a rebuild does not renumber."""
    if not os.path.exists(path):
        return {}
    codes: dict[str, int] = {}
    with open(path, "r", encoding="utf-8") as handle:
        header = None
        for line in handle:
            if line.startswith("#") or not line.strip():
                continue
            values = line.rstrip("\n").split("\t")
            if header is None:
                header = values
                continue
            entry = dict(zip(header, values))
            try:
                codes[entry["slug"]] = int(entry["code"])
            except (KeyError, ValueError):
                continue
    return codes


def build(cache: str, keep: bool) -> dict:
    paths = sorted(glob.glob(os.path.join(cache, "*.json")))
    stats = {"files": len(paths), "unreadable": 0, "no_repeat_unit": 0, "duplicate": 0}
    rows: dict[str, dict] = {}
    for path in paths:
        slug = os.path.splitext(os.path.basename(path))[0]
        record = _read(path)
        if record is None:
            stats["unreadable"] += 1
            continue
        row = _row(slug, record)
        if row is None:
            stats["no_repeat_unit"] += 1
            continue
        rows[slug] = row

    # One polymer, one code. Two cache files for the same name happen where the same
    # polymer was queried under two spellings; the fuller of the two wins and the other is
    # dropped. No investigation of why -- this is a lookup table.
    best: dict[str, str] = {}
    for slug, row in rows.items():
        key = row["name"].casefold()
        previous = best.get(key)
        if previous is None or _completeness(row) > _completeness(rows[previous]):
            best[key] = slug
    keptslugs = set(best.values())
    stats["duplicate"] = len(rows) - len(keptslugs)
    rows = {slug: row for slug, row in rows.items() if slug in keptslugs}

    pinned = _existing_codes(SHELF) if keep else {}
    ordered = sorted(rows)
    next_code = max(pinned.values(), default=0) + 1
    for slug in ordered:
        code = pinned.get(slug)
        if code is None:
            code = next_code
            next_code += 1
        rows[slug]["code"] = str(code)
    stats["rows"] = len(rows)
    stats["reused_codes"] = sum(1 for slug in ordered if slug in pinned)
    return {"rows": [rows[slug] for slug in ordered], "stats": stats, "cache": cache}


def _fill_counts(rows: list[dict]) -> dict[str, int]:
    return {field: sum(1 for row in rows if row.get(field))
            for field in FIELDS if field != "code"}


def write(result: dict, path: str) -> None:
    rows, stats = result["rows"], result["stats"]
    fill = _fill_counts(rows)
    total = len(rows)
    today = _dt.date.today().isoformat()
    header = [
        "# _polymer_library_bulk.tsv -- the lane's polymer shelf.",
        "#",
        "# PROVENANCE",
        "#   source     $PHYSROUTE_POLYMER_RECORD_DIR (query_polymers/cache/)",
        f"#              ({stats['files']} per-polymer JSON files, one per query)",
        "#   collected  by that project's own fetch agents, timestamps in the source range",
        "#              2025-10 to 2025-11; each row's own stamp is the `last_updated` column",
        f"#   imported   {today} by tools/build_polymer_shelf.py, offline, no network",
        "#   format     per POLYMER_DATA_REFERENCE.md v1.1 and KEY_DESCRIPTOR_25.md v1.0",
        "#              in that same source directory",
        "#",
        "# WHAT WAS DROPPED",
        f"#   {stats['files']} files in, {total} rows out.",
        f"#   {stats['unreadable']} unreadable or not shaped like a polymer record",
        f"#   {stats['no_repeat_unit']} with no repeat_unit_smiles (the source spec calls it "
        "required;",
        "#     without it there is no structure to look the polymer up by)",
        f"#   {stats['duplicate']} duplicate names (same polymer queried under two spellings; "
        "the",
        "#     entry with the higher data_completeness is kept). Not investigated further.",
        "#",
        "# HONESTY",
        "#   Nothing is computed, converted or inferred here. Every cell is copied from the",
        "#   source; a value the source leaves null is EMPTY here, not zero and not a guess.",
        "#   Tg_K/Tm_K/Td_K are dropped as redundant with the Celsius columns. Properties are",
        "#   literature values collected by an agent and are not verified against literature",
        "#   by this lane -- treat them as a screening prior, not as measurements.",
        "#",
        "# CODES ARE STABLE",
        "#   `code` is allocated once, in sorted `slug` order, and thereafter pinned by slug",
        "#   (see tools/build_polymer_shelf.py). Studies cite polymers by number, so a code",
        "#   always means the same polymer. New polymers get codes above the current maximum.",
        "#",
        "# FIELDS  (name -- meaning -- rows carrying it, out of %d)" % total,
    ]
    meaning = {
        "name": "polymer name as the source recorded it",
        "slug": "cache file stem; the stable key a code is pinned to",
        "repeat_unit_smiles": "SMILES of the repeat unit (required, so 100 %)",
        "iupac_name": "IUPAC name",
        "cas_number": "CAS registry number",
        "abbreviations": "common abbreviations, '; '-separated",
        "polymerization_method": "how it is made, free text",
        "Tg_C": "glass transition, degC",
        "Tm_C": "melting point, degC",
        "Td_C": "decomposition onset, degC",
        "density_g_cm3": "bulk density, g/cm3",
        "molar_mass_repeat_g_mol": "repeat-unit molar mass, g/mol",
        "refractive_index": "refractive index, dimensionless",
        "youngs_modulus_GPa": "Young's modulus, GPa",
        "tensile_strength_MPa": "tensile strength, MPa",
        "dielectric_constant": "relative permittivity, dimensionless",
        "dielectric_loss": "dielectric loss tangent",
        "delta_total_MPa": "Hansen/Hildebrand total solubility parameter, MPa^0.5",
        "delta_d_MPa": "Hansen dispersion term, MPa^0.5",
        "delta_p_MPa": "Hansen polar term, MPa^0.5",
        "delta_h_MPa": "Hansen hydrogen-bonding term, MPa^0.5",
        "Mn": "number-average molar mass, g/mol",
        "Mw": "weight-average molar mass, g/mol",
        "PDI": "polydispersity index Mw/Mn",
        "monomer_smiles": "SMILES the monomer descriptors were computed from",
        "monomer_MolecularWeight": "monomer molar mass, g/mol",
        "monomer_HeavyAtomCount": "non-hydrogen atoms in the monomer",
        "monomer_TPSA": "topological polar surface area, A^2",
        "monomer_XLogP": "octanol-water partition estimate",
        "monomer_Charge": "formal charge",
        "monomer_HBondDonorCount": "H-bond donors",
        "monomer_HBondAcceptorCount": "H-bond acceptors",
        "monomer_RotatableBondCount": "rotatable bonds",
        "monomer_Complexity": "PubChem molecular complexity",
        "monomer_aromatic_rings": "aromatic rings",
        "monomer_Volume3D": "3-D molecular volume, A^3",
        "data_completeness": "the source's own 0-1 fill score for that record",
        "last_updated": "when the source record was last written (ISO 8601 UTC)",
        "n_sources": "how many source URLs that record cites",
    }
    for field in FIELDS:
        if field == "code":
            header.append("#   code -- stable integer identifier -- %d" % total)
            continue
        header.append("#   %s -- %s -- %d" % (field, meaning.get(field, ""), fill[field]))
    header += [
        "#",
        "# Empty cell means the source had no value. Read it with workers/_polymer_library.py;",
        "# query it with tools/polymer_library_search.py. Rebuild with",
        "# tools/build_polymer_shelf.py rather than editing this file by hand.",
    ]

    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(header) + "\n")
        handle.write("\t".join(FIELDS) + "\n")
        for row in rows:
            handle.write("\t".join(row.get(field, "") for field in FIELDS) + "\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache", default=DEFAULT_CACHE,
                        help="directory of per-polymer JSON files (read only)")
    parser.add_argument("--renumber", action="store_true",
                        help="allocate every code from scratch; unsafe once a study cites "
                             "one")
    parser.add_argument("--out", default=SHELF)
    args = parser.parse_args(argv)

    if not os.path.isdir(args.cache):
        print(json.dumps({"error": f"no such cache directory: {args.cache}"}, indent=1))
        return 2
    result = build(args.cache, keep=not args.renumber)
    write(result, args.out)
    print(json.dumps({"shelf": args.out, **result["stats"]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
