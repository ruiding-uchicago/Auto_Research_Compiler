# Third-party code and data

ARC's own code is licensed under MIT ([`LICENSE`](LICENSE)) and its own data under CC BY 4.0
([`LICENSE-DATA`](LICENSE-DATA)). This file lists every third-party component that ships in the
repository, with its source and license, and the third-party inputs that users obtain
themselves. Each module keeps a detailed record:

| Module | Detailed record |
|---|---|
| `verifier/` | [`verifier/THIRD_PARTY.md`](verifier/THIRD_PARTY.md), [`verifier/ENVIRONMENTS.md`](verifier/ENVIRONMENTS.md) |
| `schema/` | [`schema/DATA_SOURCES.md`](schema/DATA_SOURCES.md) |
| `benchmark/` | [`benchmark/DATA_SOURCES.md`](benchmark/DATA_SOURCES.md) |
| `sweeps/` | [`sweeps/DATA_SOURCES.md`](sweeps/DATA_SOURCES.md) |
| `figures/` | [`figures/README.md`](figures/README.md) (Data) |
| `scikgfm/` | [`scikgfm/DATA_SOURCES.md`](scikgfm/DATA_SOURCES.md), [`scikgfm/third_party/ULTRA/NOTICE.md`](scikgfm/third_party/ULTRA/NOTICE.md) |
| `sci_expert/` | this file |

## 1. Third-party code shipped in this repository

| Path | Component | Source | License |
|---|---|---|---|
| `scikgfm/third_party/ULTRA/` | ULTRA, the knowledge-graph foundation model architecture, training loop and ranking protocol, vendored at commit `427966ad8ed60420eef034063d44f3153addff90` with the changes recorded in `NOTICE.md` | https://github.com/DeepGraphLearning/ULTRA; M. Galkin, X. Yuan, H. Mostafa, J. Tang, Z. Zhu, *Towards Foundation Models for Knowledge Graph Reasoning*, ICLR 2024, arXiv:2310.04562 | MIT, Copyright (c) 2023 MilaGraph; full text in `scikgfm/third_party/ULTRA/LICENSE` |

## 2. Third-party data shipped in this repository

### `verifier/`

| Path | Content | Source | License |
|---|---|---|---|
| `verifier/workers/_complex_library_bulk.tsv` (FreeSolv slice), `_complex_library_extra.json` | Neutral solutes with experimental hydration free energies | FreeSolv v0.52, D. L. Mobley and J. P. Guthrie, *J. Comput.-Aided Mol. Des.* 28, 711 (2014), doi:10.1007/s10822-014-9747-x | CC BY 4.0 |
| `verifier/workers/_complex_library_bulk.tsv` (PFAS and contaminant slices) | EPA DSSTox substances, PFAS selected by the PFASSTRUCT definition | US EPA DSSTox; PFASSTRUCT, https://github.com/mrmsds/pfasstruct | DSSTox: US Government work, public domain; PFASSTRUCT: MIT |
| `verifier/workers/_complex_library_fingerprints.bin` | Morgan fingerprints of the molecular shelf | Derived from the rows above | Same as the rows it derives from |
| `verifier/workers/_inorganic_device_library_bulk.tsv` | Electronic, dielectric and elastic descriptors of 305 bulk crystals retrieved through OPTIMADE; Magpie composition averages | Materials Project, JARVIS-DFT, OQMD, Alexandria; L. Ward et al., *npj Comput. Mater.* 2, 16028 (2016) | Materials Project, OQMD, Alexandria: CC BY 4.0; JARVIS-DFT: NIST open license, NIST acknowledged as the source |
| `verifier/workers/_ester_library_extra.json` | Measured gas-phase elimination activation energies of tert-butyl esters | Primary articles cited per entry, read from the NIST Chemical Kinetics Database | Published experimental values, cited per entry |
| `verifier/workers/_mie_coated_permittivity_rakic.csv` | Lorentz-Drude parameters of Au and Ag | A. D. Rakić et al., *Appl. Opt.* 37, 5271 (1998), doi:10.1364/AO.37.005271 | Published physical parameters, cited |
| `verifier/workers/_raspa_library_extra.json`, `verifier/library/adsorbates/` | Guest molecule definitions and force-field blocks | RASPA3, https://github.com/iRASPA/RASPA3 | MIT, Copyright (c) 2023 D. Dubbeldam, S. Calero, T. J. H. Vlugt and R. Q. Snurr; full text in `verifier/library/adsorbates/LICENSE-RASPA3.md` |
| `verifier/physlite/_tables.py` | Detailed-balance efficiency envelopes integrated from the AM1.5G spectrum | ASTM G173-03 reference spectrum | Derived values; the spectrum itself is not shipped |
| `verifier/studies/pfos_bcd_rgfet_audit/sources/literature_claims.json` | Transcribed device values | Y. Wang et al., *Nature Water* 3, 1187 (2025), doi:10.1038/s44221-025-00505-9 | Published values, cited |
| `verifier/studies/pfos_bcd_rgfet_audit/outputs/EMPIRICAL_DATA.json` | Device-response values from the Figure 1-3 source data | Figshare, doi:10.6084/m9.figshare.29906609.v1 | CC BY 4.0 |
| `verifier/studies/co_oxidation_catalyst/config.py` (`CATMAP_FORMATION_E_EV`) | Periodic-DFT formation and transition-state energies | CatMAP tutorial energy table, attributed to F. Falsig et al., *Angew. Chem. Int. Ed.* 47, 4835 (2008), doi:10.1002/anie.200801479 | Published values, cited |

Engine and study code cite every physical constant and literature value where it is used.

### `sweeps/`

| Records | Fields | Source | License |
|---|---|---|---|
| `S00`, `S04` (records with `params.source = "c2db"`) | candidate names, band gaps and effective masses of 2-D materials | C2DB, M. N. Gjerding et al., *2D Mater.* 8, 044002 (2021), doi:10.1088/2053-1583/ac1059 | CC BY-SA 4.0; these fields are redistributed under the same license |
| `S02`, `S08`, `S09`, `S14`, `S17` to `S21` | bulk-crystal formulas and descriptors | Materials Project, JARVIS-DFT, OQMD, Alexandria through OPTIMADE | CC BY 4.0; JARVIS-DFT under the NIST open license |
| `S24` | framework names, formulas and cell descriptors | CoRE MOF 2019, Y. G. Chung et al., *J. Chem. Eng. Data* 64, 5985 (2019), doi:10.1021/acs.jced.9b00835 | CC BY 4.0 |
| `S25`, GPU `pack2/job_e` | zeolite framework type codes only | International Zeolite Association, Database of Zeolite Structures | Identifiers only; no structure data is redistributed |

### `schema/`

The schema is written by the ARC authors. The material dictionary cites sample papers by DOI,
as bibliographic identifiers; no text from the cited papers is reproduced.

### `benchmark/`

The 50 frontier-model answers were generated by the authors with `gpt-5.6-sol` and
`claude-fable-5`, one isolated conversation per brief. The providers' terms of service assign
rights in model output to the user who generated it; the answers are released under the
repository's data license. Responses that cite publications do so by URL; the cited works are
not included.

### `scikgfm/`

No graph data ships in this repository. The released fold-F checkpoint was pretrained on the
118 graphs of the fold-F mixture, which includes ShareAlike sources, so the checkpoint is
distributed under CC BY-SA 4.0; [`scikgfm/DATA_SOURCES.md`](scikgfm/DATA_SOURCES.md) credits every source graph
with its URL, license and build script, marks ShareAlike sources and the sources flagged
"check terms before use", and records the one non-public target graph.

## 3. Third-party inputs users obtain themselves

| Input | Used by | Where documented |
|---|---|---|
| Physics solver packages (PySCF, xtb, FAIRChem UMA, OpenMM, Meep, DEVSIM, ngspice, RASPA3, CADET, PyBaMM, Cantera, scikit-fem and others) | `verifier/` engines | `verifier/ENVIRONMENTS.md` |
| IZA zeolite frameworks, CoRE MOF 2019 frameworks, OPTIMADE structure snapshots | adsorption engines and studies | `verifier/THIRD_PARTY.md`, Part 2, with rebuild scripts in `verifier/library/tools/` |
| 2DMatPedia, C2DB and MC2D sheet data | `uma_sheet_adsorption`, `sheet_gate_capacitance` | `verifier/THIRD_PARTY.md`, Part 2 |
| CIE colour-matching functions, illuminant D65, CIEDE2000 test pairs; monomer descriptor and absorbance spectrum tables | `solution_colour_metric`, `conjugated_monomer_excitation` | `verifier/THIRD_PARTY.md`, Part 2 |
| Study source data (Figshare source data, Ferg-Lab structures, publisher supplementary information) | `pfos_bcd_rgfet_audit`, `pfas_gc5a_receptor_screen` | the studies' `SOURCES.md` files, with SHA-256 checks |
| The 149 public panel graphs | SciKGFM pretraining and evaluation | `scikgfm/DATA_SOURCES.md`, `scikgfm/data_pipeline/README.md` |
| ULTRA comparator checkpoints (`ultra_3g.pth`, `ultra_50g.pth`) | SciKGFM comparators | https://github.com/DeepGraphLearning/ULTRA |
| Base model `Qwen/Qwen3.5-9B`, judge model `google/gemma-4-26b-a4b-it` | Sci-Expert evaluation | `sci_expert/README.md` |
| Items of the 54 held-out benchmarks | Sci-Expert evaluation | each benchmark's own release |
| Arial font | `figures/` | installed on the user's system |
