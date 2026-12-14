#!/usr/bin/env python3
"""Roll the per-family manifests up into `library/MANIFEST.json`.

    python3 library/tools/build_manifest.py

One file that answers: what is in here, how many, where did it come from, what does it
hash to, and which entries the engine cannot actually run and why.
"""

from __future__ import annotations

import collections
import hashlib
import json
from pathlib import Path

LANE = Path(__file__).resolve().parents[2]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(relative: str):
    path = LANE / relative
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def main() -> None:                                                     # noqa: C901
    families: dict = {}

    zeolites = load("library/zeolites/manifest.json")
    if zeolites:
        records = zeolites["frameworks"]
        rings = collections.Counter(r["max_ring"] for r in records.values())
        families["iza_zeolite"] = {
            "kind": "raspa_framework",
            "count": len(records),
            "intake": "workers/_raspa_library_bulk.tsv -> library/zeolites/fixture",
            "source": "IZA-SC Database of Zeolite Structures, idealised all-silica CIFs, "
                      "one per approved framework type code",
            "frozen_source": "library/zeolites/source_cif (270 CIFs + a download record "
                             "carrying the sha256 of each)",
            "force_field": zeolites["framework_model"],
            "force_field_sha256": zeolites["force_field_sha256"],
            "shared_fixture": True,
            "largest_ring_histogram": {str(k): v for k, v in sorted(rings.items(),
                                                                   key=lambda kv: kv[0])},
            "channel_dimensionality": dict(collections.Counter(
                r["channel_dimensionality"] for r in records.values())),
            "not_runnable_within_declared_box": sorted(
                code for code, r in records.items()
                if not r["runnable_within_declared_box"]),
            "note": "the one framework family where raspa3_gcmc's dominant approximation "
                    "is not an approximation: an uncharged all-silica framework under "
                    "ChargeMethod=None is exact, and the Lennard-Jones parameters are "
                    "TraPPE-zeo rather than generic UFF",
        }

    mofs = load("library/core_mof/manifest.json")
    selection = load("library/core_mof/selection.json")
    if mofs:
        records = mofs["frameworks"]

        def band_of(pld: float) -> str:
            for low, high in ((2.6, 3.3), (3.3, 3.8), (3.8, 5.0), (5.0, 7.0),
                              (7.0, 10.0)):
                if low <= pld < high:
                    return f"{low:g}-{high:g}"
            return ">=10"

        bands: dict[str, int] = collections.Counter()
        metals: dict[str, int] = collections.Counter()
        oms = collections.Counter()
        for record in records.values():
            bands[band_of(record["PLD"])] += 1
            oms["has_open_metal_site" if record["has_oms"]
                else "no_open_metal_site"] += 1
            for metal in set(record["metals"] or ["(metal-free)"]):
                metals[metal] += 1
        atom_counts = sorted(r["atom_count"] for r in records.values())

        families["core_mof_2019"] = {
            "kind": "raspa_framework",
            "count": len(records),
            "intake": "workers/_raspa_library_bulk.tsv -> library/core_mof/fixture",
            "source": "CoRE MOF 2019 ASR, Chung et al., J. Chem. Eng. Data 2019, 64, "
                      "5985-5998",
            "population": selection["source"] if selection else None,
            "eligible_after_tier0": selection["eligible_after_tier0"] if selection else None,
            "tier0_refusals": selection["tier0_refusals"] if selection else None,
            "min_pld_A": selection.get("min_pld_A") if selection else None,
            "pld_floor_rationale": (selection.get("pld_floor_rationale")
                                    if selection else None),
            "kinetic_diameters_A": (selection.get("kinetic_diameters_A")
                                    if selection else None),
            "strata": len(selection["strata"]) if selection else None,
            "selection_rule": selection["selection_rule"] if selection else None,
            "everything_eligible_is_shelved": (bool(selection.get("take_everything_eligible"))
                                               if selection else None),
            "by_pld_band_A": {band: bands[band] for band in
                              ("2.6-3.3", "3.3-3.8", "3.8-5", "5-7", "7-10", ">=10")
                              if band in bands},
            "by_open_metal_site": dict(oms),
            "by_metal": dict(metals.most_common()),
            "atoms_per_cell": {"min": atom_counts[0],
                               "median": atom_counts[len(atom_counts) // 2],
                               "max": atom_counts[-1],
                               "total": sum(atom_counts)},
            "metadata_csv": "library/core_mof/ASR-public_12020.csv",
            "metadata_csv_sha256": sha256(LANE / "library/core_mof/ASR-public_12020.csv")
            if (LANE / "library/core_mof/ASR-public_12020.csv").is_file() else None,
            "force_field": mofs["framework_model"],
            "force_field_sha256": mofs["force_field_sha256"],
            "elements_in_force_field": mofs["elements_in_force_field"],
            "shared_fixture": True,
            "generation_cost": mofs["generation_cost"],
            "not_runnable_within_declared_box": sorted(
                key for key, r in records.items()
                if not r["runnable_within_declared_box"]),
            "note": "generic UFF by element with zero framework charges. That is the "
                    "dominant error in a MOF screen -- measured at a factor of 9.5 in "
                    "loading against IRMOF-1's own force field -- and a loading computed "
                    "on it is a screening number, not a prediction. The shelf is every "
                    "structure that admits any molecule at all rather than a sample, "
                    "because framework_code is a hard enum with no artifact intake: what "
                    "is not shelved cannot be reached. Each entry carries its own PLD so "
                    "a study applies its adsorbate's kinetic-diameter floor at selection "
                    "time",
        }

    adsorbates = load("library/adsorbates/manifest.json")
    if adsorbates:
        origins = collections.Counter(r["origin"] for r in adsorbates["adsorbates"].values())
        families["adsorbate"] = {
            "kind": "raspa_adsorbate",
            "count": len(adsorbates["adsorbates"]),
            "intake": "workers/_raspa_library_extra.json -- the adsorbates stay in the JSON "
                      "side file because there are nineteen of them and every one is "
                      "hand-annotated; the definition files are copied into every framework "
                      "fixture",
            "source": "RASPA3's own molecule definitions and force fields",
            "by_origin": dict(origins),
            "names": [r["name"] for _, r in sorted(adsorbates["adsorbates"].items(),
                                                   key=lambda kv: int(kv[0]))],
            "guest_force_field_sha256": adsorbates["guest_force_field_sha256"],
        }

    optimade = load("library/optimade/manifest.json")
    if optimade:
        bundle = load("library/optimade/crystals.json") or {}
        families["optimade_crystal"] = {
            "kind": "crystal_structure_artifact",
            "count": (optimade.get("counts", {}).get("shipped")
                      or bundle.get("count") or len(bundle.get("entries", []))),
            "intake": "src/artifacts.py crystal_structure -> uma_solid_migration",
            "bundle": "library/optimade/crystals.json",
            "frozen_source": "library/optimade/raw "
                             f"({optimade.get('counts', {}).get('raw_files')} verbatim "
                             f"provider responses)",
            "source": "OPTIMADE, frozen snapshot, multi-provider",
            "by_provider": optimade.get("by_provider"),
            "by_bucket": optimade.get("by_bucket"),
            "cubicity_bands": optimade.get("by_cubicity_band"),
            "failure_taxonomy": optimade.get("failure_taxonomy"),
            "known_limitations": optimade.get("known_limitations"),
            "detail": "library/optimade/manifest.json",
        }

    index = load("library/code_index.json")
    shelf = LANE / "workers/_raspa_library_bulk.tsv"
    payload = {
        "what": "Inorganic structure library for the physroute candidate lane. Two intake "
                "paths: RASPA frameworks through workers/_raspa_library_bulk.tsv and "
                "adsorbates through workers/_raspa_library_extra.json, and "
                "crystal_structure artifacts through src/artifacts.py.",
        "offline": "Every byte here is frozen on disk. The fetch scripts in library/tools "
                   "are one-off provenance records and nothing in the lane calls them at "
                   "run time.",
        "families": families,
        "totals": {
            "raspa_frameworks": sum(f["count"] for f in families.values()
                                    if f["kind"] == "raspa_framework"),
            "raspa_adsorbates": sum(f["count"] for f in families.values()
                                    if f["kind"] == "raspa_adsorbate"),
            "crystal_structure_artifacts": sum(f["count"] for f in families.values()
                                               if f["kind"] == "crystal_structure_artifact"),
            "entries": sum(f["count"] for f in families.values()),
        },
        "code_allocation": {
            "framework_codes": (f"2..{max(e['code'] for e in index['framework_codes'])}"
                                if index and index["framework_codes"] else None),
            "adsorbate_codes": (f"2..{max(e['code'] for e in index['adsorbate_codes'])}"
                                if index and index["adsorbate_codes"] else None),
            "builtin_reserved": "framework 0 MFI_SI, 1 IRMOF-1; adsorbate 0 methane, "
                                "1 CO2 -- pinned into retained records and never shadowed",
            "pinning": "library/code_pins.json is an append-only name -> code ledger. "
                       "Every code already shipped is reused, a new framework takes the "
                       "first code above the highest pinned one, and a move is refused "
                       "loudly. That is what let the shelf grow from 1,270 frameworks to "
                       f"{len(index['framework_codes']) if index else 0} without "
                       "renumbering anything a retained record points at.",
            "index": "library/code_index.json",
        },
        "bulk_shelf": {
            "file": "workers/_raspa_library_bulk.tsv",
            "megabytes": round(shelf.stat().st_size / 1e6, 2) if shelf.is_file() else None,
            "rows": sum(1 for _ in open(shelf, encoding="utf-8")) if shelf.is_file() else 0,
            "why_tsv": "workers/_raspa_library.py is imported by every worker and by the "
                       "engine registry. Measured at this size the same table costs 24 ms "
                       "as a TSV and 54 ms as a JSON object, so the bulk moved to a TSV "
                       "and the JSON side file kept the hand-annotated entries -- the same "
                       "split, and the same collision rules, as _complex_library_bulk.tsv.",
        },
        "rebuild": [
            "python3 library/tools/build_adsorbates.py --raspa <raspa3 source root>",
            "$PHYSROUTE_UMA_PYTHON library/tools/build_zeolite_fixture.py",
            "python3 library/tools/select_core_mof.py --all",
            "$PHYSROUTE_UMA_PYTHON library/tools/build_core_mof_fixtures.py",
            "python3 library/tools/build_optimade_artifacts.py",
            "python3 library/tools/build_library_side_file.py",
            "python3 library/tools/build_manifest.py",
        ],
    }
    gate = load("library/gate_report.json")
    if gate:
        payload["gate_report"] = "library/gate_report.json"
    (LANE / "library/MANIFEST.json").write_text(
        json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload["totals"], indent=1))


if __name__ == "__main__":
    main()
