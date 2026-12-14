# Framework library

`raspa3_gcmc` reads adsorbent frameworks from fixtures under this directory and from the
framework shelf `workers/_raspa_library_bulk.tsv`. The framework structures come from the
IZA-SC Database of Zeolite Structures, CoRE MOF 2019 and OPTIMADE providers; they are
fetched and built locally with the scripts in `tools/` (see `../THIRD_PARTY.md`).

| Script | Output |
|---|---|
| `tools/fetch_iza_zeolites.py`, `tools/fetch_iza_metadata.py` | IZA framework CIFs and metadata |
| `tools/build_zeolite_fixture.py` | `zeolites/` fixtures (P1-expanded, with force fields) |
| `tools/select_core_mof.py`, `tools/build_core_mof_fixtures.py` | `core_mof/` fixtures from an unpacked CoRE MOF 2019 release (`PHYSROUTE_CORE_MOF_2019`) |
| `tools/fetch_optimade_snapshot.py`, `tools/build_optimade_artifacts.py` | `optimade/` snapshots and artifacts |
| `tools/build_adsorbates.py` | `adsorbates/` from the RASPA3 example molecules (`--raspa <RASPA3 source root>`) |
| `tools/build_library_side_file.py` | `workers/_raspa_library_bulk.tsv`, `code_index.json`, `code_pins.json` |
| `tools/build_manifest.py`, `tools/check_library_gates.py` | `MANIFEST.json`, `gate_report.json` |

`adsorbates/` ships with this repository: guest molecule definitions and the guest-side
force-field blocks, each entry naming the RASPA3 file or paper it comes from.

The structure scripts need an interpreter with ASE and pymatgen (`$PHYSROUTE_UMA_PYTHON`);
the fetch and selection scripts need only the standard library.
