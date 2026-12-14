"""Registry of the 149 public scientific knowledge graphs that the SciKGFM pretraining panel builds.

The full panel holds 150 graphs. The 150th, the field-effect sensor device graph that anchors the
`target` layer, is not public and has no entry here.

Each entry records:
  layer    near | bridge | far   (topology distance from the device target)
  role     source | source-only  (both roles enter pretraining; `source-only` graphs were never scored
                                  as targets in the earlier transfer matrix)
  fmt      raw format of the upstream release
  license  license string recorded at harvest time (see DATA_SOURCES.md for URLs and notes)
  domains  subject tags
  source   provenance: upstream release, DOI or URL, harvest scale and triple encoding
Optional fields: share_alike / separate_layer (ShareAlike data), primary_doi, upstream_dataset_ids,
generation_process, extraction_pipeline, retrieved_at, redistribute, license_needs_human_review.

Paths: raw downloads go to $SCIKGFM_DATA/raw/<kg>/, processed graphs to $SCIKGFM_DATA/processed/<kg>/.
SCIKGFM_DATA defaults to <module root>/data.
"""
from __future__ import annotations

import os

# this file lives at <module root>/data_pipeline/registry.py
MODULE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(MODULE_ROOT, "data")
RAW = os.path.join(DATA_ROOT, "raw")
PROCESSED = os.path.join(DATA_ROOT, "processed")
SANITY = os.path.join(DATA_ROOT, "sanity")

REGISTRY: dict[str, dict] = {
    "matkg": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['functional', 'energy', 'polymer', 'synthesis'],
        "source": 'zenodo:10144972 (concept 10.5281/zenodo.10022726)',
    },
    "mkg": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'json',
        "license": 'unspecified',
        "domains": ['property-application', 'synthesis'],
        "source": 'github:MasterAI-EAM/Material-Knowledge-Graph (sample)',
    },
    "mekg": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'neo4j',
        "license": 'CaltechDATA',
        "domains": ['workflow'],
        "source": 'caltechdata:10.22002/h88fq-dk449 (5.51GB)',
    },
    "enanomapper": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'ambit-json',
        "license": 'CC-BY',
        "domains": ['nanomaterial', 'assay-endpoint'],
        "source": ('apps.ideaconsult.net AMBIT REST (DBs nanoreg1/nanoreg2/gracious/calibrate; 283 '
                   'substances / 7550 studies). NB: api.ideaconsult.net gateway is defunct.'),
    },
    "nanomine": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'xml',
        "license": 'CC-BY',
        "domains": ['nanocomposite'],
        "source": ('github:nfinan/xmlfiles (materialsmine_xmls/, 1126 curated PNC records; live '
                   'materialsmine.org/wi/sparql endpoint defunct 2026-06)'),
    },
    "mofkg": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'neo4j-json',
        "license": 'unspecified',
        "domains": ['mof-framework'],
        "source": 'github:MontageBai/KGFM (npj 2025)',
    },
    "battery": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['battery'],
        "source": 'figshare:10.6084/m9.figshare.11888115',
    },
    "twodmatpedia": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC0',
        "domains": ['2d-materials'],
        "source": 'github:migueldiascosta/2dmatpedia + figshare:7699910',
    },
    "mc2d": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC-BY-4.0',
        "domains": ['2d-heterostructure'],
        "source": ('materialscloud archive 17gf6-84915 (DOI 10.24435/materialscloud:36-nd): '
                   'structure_2d.json 3078 monolayers + lattice_matching.zip'),
    },
    "thermoelectric": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['thermoelectric'],
        "source": 'figshare:10.6084/m9.figshare.19658787',
    },
    "perovskite": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['perovskite-device', 'device-fabrication-process'],
        "source": ('v2 (2026-07-19, upgraded from the original 14-relation/613,654-triple flat cut): NOMAD '
                   "'Perovskite Solar Cell Database Project' descriptors export (perovskitedatabase.com; DOI"
                   ' 10.17172/NOMAD/2024.09.24-1; CC-BY-4.0 verified still active), 41,916 devices, now '
                   'using 34/47 raw columns (was 14/47) rebuilt as a device/process hierarchy: '
                   'dev-has_layer->layer:{etl,htl,perovskite,backcontact}, '
                   'layer-has_material/deposited_by/has_thickness/deposited_at_humidity->..., '
                   'perovskite-layer additionally carries A/B/X-site ions, composition, DMF:DMSO ratio, '
                   'bandgap, and reified anneal conditions (temperature/duration/humidity/thermal-exposure);'
                   ' JV performance (PCE/Voc/Jsc/FF) and T80 stability are reified onto per-device '
                   'meas:jv_*/meas:stab_* nodes (cell aperture area is a genuine shared measurement '
                   'condition). All continuous properties use per-KG quartile bins with open-ended outer '
                   'edges (not qualitative low/very-high). pvkdev:<row> device ids are unchanged from v1 '
                   '(identical 41,916-id set, verified). 25 relation types, 1,303,412 triples, 258,178 '
                   'entities (was 14 rel / 613,654 triples / ~140k ents). Element/ion tails that correspond '
                   'to real periodic-table species (Cs/Pb/Sn/Br/I/Cl) use the corpus-wide `elem:` prefix to '
                   'bridge with supercon/bandgap/mdf_dblperov.'),
    },
    "catalysis_hub": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'graphql',
        "license": 'public (catalysis-hub.org / SUNCAT)',
        "domains": ['surface-catalysis', 'reaction-energetics'],
        "source": ('Catalysis-Hub Relay GraphQL api.catalysis-hub.org/graphql (reactions table, >200k DFT '
                   'surface-reaction energies / 144 pubs). RDS catalysishub.*.rds.amazonaws.com + cathub '
                   'client are DEAD (NXDOMAIN); flaky Heroku dyno needs JSON body + hard retries, hard-caps '
                   "200/page. base64('arrayconnection:<offset>') cursor enables parallel offset paging. Even"
                   ' ~12.5% stride sample (125x200) over first 200k reactions -> typed KG '
                   '(surf)-catalyzes->(rxn)-has_reaction_energy->(class), +method/pub/adsorbate/element; '
                   'year 100% doi 81% from pub table.'),
    },
    "sciglass": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'ODbL',
        "domains": ['glass'],
        "source": ('EPAM SciGlass (github:epam/SciGlass, ~422k glass compositions, ODbL). Official release ='
                   ' MS Access 2.0 (Jet 2.0) select.MDB/Property.mdb, unreadable by '
                   'mdbtools/access_parser/Jackcess on this platform; harvested from the verbatim plain-text'
                   ' fork github:drcassar/SciGlass (select/SciGK.csv.zip). Independent glass subdomain: '
                   'oxide composition -> measured properties (Tg, density, refractive index, Abbe, thermal '
                   'expansion, liquidus/softening/melting). Deterministic 22k-glass sample.'),
    },
    "supercon": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'tsv',
        "license": 'CC-BY-4.0',
        "domains": ['superconductor'],
        "source": ('NIMS MDR SuperCon Datasheet Ver.220808 (DOI 10.48505/nims.3837; readme/codebook '
                   '10.48505/nims.3740). Oxide&Metallic wide TSV (33407 sample records x 191 cols); ~52% '
                   'representative subset -> ~110k triples (Material-element / Tc / structure / '
                   'crystal-system / sample-form / prep-method).'),
    },
    "cod": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC0',
        "domains": ['crystallography', 'experimental-crystal'],
        "source": ('crystallography.net/cod REST result.php?year=<Y>&format=csv (full data-table metadata '
                   'per year; server filters retracted/errors/duplicate/theoretical). 527602 clean '
                   'experimental entries harvested; representative ~25.7k-record stride-subset over COD id →'
                   ' 194995 triples.'),
    },
    "hymarc": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'public (DOE HyMARC data hub)',
        "domains": ['hydrogen-storage'],
        "source": ('HyMARC HydStorMatDB / HydPark (dataset ad580d95..., resource 775e172f... '
                   'hydstormatdb-hydpark.csv; 2722 hydrides). Live datahub.hymarc.org migrated to SPA '
                   'datahub-hymarc.nlr.gov (old CSVs 404); recovered from Internet Archive snapshot '
                   '20240708162849.'),
    },
    "bandgap": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'MIT',
        "domains": ['semiconductor-bandgap'],
        "source": ('figshare:10.6084/m9.figshare.14079863 (ChemDataExtractor auto-generated semiconductor '
                   'band-gap DB, Dong & Cole; Bandpgap_database_v2/Bandgap.csv, 100236 text-mined records)'),
    },
    "corrdata": {
        "layer": 'near',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'NIST-public-domain',
        "domains": ['corrosion', 'alloy-environment'],
        "source": ('NIST opendata 1851 CORR-DATA_Database.zip (DOI 10.18434/M3TH4R); NACE-NIST Corrosion '
                   'Data Program 1982-1997, 24,721 observation records reified as '
                   '(material)-corrodes_in->(environment) + corrosion-rate/temp/conc values'),
    },
    "hea": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'paper (no LICENSE file)',
        "domains": ['high-entropy-alloys', 'mechanical', 'phase-stability'],
        "source": ('MERGE of github:CitrineInformatics/MPEA_dataset (MPEA_dataset.csv, 1545 exp. mechanical '
                   'records w/ DOI+year) + github:Iman-Peivaste/ML_HEAs_Phase_Dataset '
                   '(Dataset/dataset11252_79.csv, phase + computed thermo descriptors). '
                   'raw.githubusercontent.com paths; elements shared across both sources'),
    },
    "jarvis_dft": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'python-figshare',
        "license": 'public-domain (NIST)',
        "domains": ['dft-materials'],
        "source": ("JARVIS-DFT dft_3d via jarvis-tools (jarvis.db.figshare.data('dft_3d'); 93,902 OptB88vdW "
                   'DFT materials, DOI 10.1016/j.commatsci.2025.114063, figshare '
                   '10.6084/m9.figshare.6815699). Representative 8k-material subset -> ~93k triples: '
                   '(material)-has_<prop>->(quartile/physical class) for '
                   'formation-energy/bandgap/ehull/density/bulk+shear-modulus/magnetism + relational '
                   'contains_element / has_crystal_system / has_space_group / has_dimensionality'),
    },
    "pemfc_npmc": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'paper (no LICENSE file)',
        "domains": ['electrocatalysis', 'pemfc'],
        "source": ('github:ruiding-uchicago/Designing-AI-aided...nonprecious-metal-electrocatalyst (Angew '
                   '2020, 10.1002/ange.202006928)'),
    },
    "mea": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'paper',
        "domains": ['fuel-cell-mea'],
        "source": ('github:ruiding-uchicago/Applying-ML...Membrane-Electrode-Assembly (J Mater Chem A 2021, '
                   '10.1039/d0ta12571g)'),
    },
    "zif_orr": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'paper',
        "domains": ['orr-electrocatalyst', 'zif-derived'],
        "source": ('github:ruiding-uchicago/ZIF-ORR-machine-learning (ACS Catal 2021, '
                   '10.1021/acscatal.1c01473)'),
    },
    "pem_electrolyzer": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'paper',
        "domains": ['pem-electrolyzer-device'],
        "source": ('github:ruiding-uchicago/PEM_Electrolyzer (ACS SusChemEng 2022, '
                   '10.1021/acssuschemeng.1c08522)'),
    },
    "co2rr": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'paper',
        "domains": ['co2rr-electrocatalysis', 'single-atom-catalyst'],
        "source": ('github:ruiding-uchicago/CO2RR_Machine-Learning (master branch; Nano Research 2022, '
                   '10.1007/s12274-022-4763-y)'),
    },
    "matgo": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'paper',
        "domains": ['electrocatalysis', 'literature-mining'],
        "source": ('github:ruiding-uchicago/InCrEDible-MaT-GO (ACS Catal 2023, 10.1021/acscatal.3c01914)'),
    },
    "dash": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC0/CC-BY + MIT',
        "domains": ['oer-electrocatalyst', 'catalyst-device'],
        "source": ('github:ruiding-uchicago/DASH + dryad:10.5061/dryad.nk98sf83g (Sci Adv 2024, '
                   '10.1126/sciadv.adr9038)'),
    },
    "oqmd": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'json-api',
        "license": 'CC-BY-4.0',
        "domains": ['ht-dft', 'formation-energy', 'phase-stability'],
        "source": ('oqmd.org RESTful API /oqmdapi/formationenergy (1,407,395 rows; deterministic stride '
                   'sample, no RNG). VASP/PBE high-throughput, Saal et al. JOM 65:1501 '
                   '(10.1007/s11837-013-0755-4) + Kirklin et al. npj Comput Mater 1:15010 '
                   '(10.1038/npjcompumats.2015.10). License VERIFIED verbatim on the oqmd.org front page: '
                   "'The data in OQMD is licensed under CC-BY 4.0', linking "
                   'creativecommons.org/licenses/by/4.0/. Structure origin (ICSD-derived vs OQMD-generated '
                   'prototype decoration) is encoded per material via has_structure_origin.'),
    },
    "tcod": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC0',
        "domains": ['theoretical-crystallography', 'computed-structure'],
        "source": ('crystallography.net/tcod result.php?format=csv&text=%25 (FULL db, 7490 entries, no '
                   'subsampling). Computed/theoretical crystal structures; the orthogonal computational '
                   "sibling of the experimental `cod` KG (COD's own query filter excludes "
                   "method='theoretical'). License verbatim from the TCOD front page: 'All data in the TCOD "
                   'and the database itself are dedicated to the public domain and licensed under the CC0 '
                   "License.'"),
    },
    "qmof": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['mof-framework', 'ht-dft', 'electronic-structure'],
        "source": ('figshare:10.6084/m9.figshare.13147324 v18, qmof_database/qmof.csv (20,372 MOFs). License'
                   " VERIFIED from the figshare API license field: {'value':1,'name':'CC BY 4.0'}. Rosen et "
                   'al., Matter 4:1578 (10.1016/j.matt.2021.02.015). HYBRID LINEAGE: input STRUCTURES come '
                   'from CSD/CoRE MOF/hypothetical generators (not independent, ~91% flagged synthesized), '
                   'but all DFT (PBE-D3BJ/HLE17/HSE06) was recomputed by the QMOF authors in one workflow '
                   '(independent). Band gaps are reified per functional.'),
    },
    "phonondb": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'md-manifest+json',
        "license": 'CC-BY-4.0',
        "domains": ['phonons', 'lattice-dynamics', 'thermodynamics'],
        "source": ('UNION of two ab-initio phonon DBs, both keyed by Materials Project ids: (a) '
                   'PhononDB@MDR/NIMS via github:atztogo/phonondb manifests (10,034 harmonic + 4,811 LTC; '
                   "VASP+phonopy finite displacement, PBEsol; license 'Creative Commons BY Attribution 4.0 "
                   "International' read off mdr.nims.go.jp record pages; MDR DOI field is EMPTY so no "
                   'per-record DOI exists) and (b) Petretto et al. parsed phonon data, '
                   'figshare:10.6084/m9.figshare.5649298.v1, license field literally CC0 (1,521 materials; '
                   'ABINIT DFPT, PBE; 10.1038/sdata.2018.65). The original phonondb.mtl.kyoto-u.ac.jp is '
                   'DEAD (no DNS). MDR ships only per-material phonopy force-constant archives with NO '
                   'tabulated observables, so observables come from Petretto and MDR contributes the '
                   'manifest; temperature-dependent thermodynamics are reified.'),
    },
    "zeosyn": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'xlsx',
        "license": 'MIT',
        "domains": ['zeolite-synthesis', 'hydrothermal-synthesis', 'osda'],
        "source": ('github:eltonpan/zeosyn_dataset dataset/ZEOSYN.xlsx + zeolite_descriptors.csv + '
                   'osda_descriptors.csv (ZeoSyn, ACS Cent Sci 2024, 10.1021/acscentsci.4c00297; 23,961 '
                   'literature zeolite synthesis routes / 232 IZA framework codes / 843 OSDAs; triples '
                   'encode route -uses_osda/uses_precursor/crystallized_at_temperature/yields_framework-> '
                   'with gel ratios and thermal schedule binned into physical regimes)'),
    },
    "ceder_synth": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC-BY-4.0',
        "domains": ['inorganic-synthesis', 'text-mined-recipes', 'solid-state-synthesis', 'solution-synthesis'],
        "source": ('figshare:10.6084/m9.figshare.9722159.v3 (solid-state, 19,488 reactions; Sci Data 2019, '
                   '10.1038/s41597-019-0224-1) + figshare:10.6084/m9.figshare.16583387.v4 (solution-based, '
                   '35,675 recipes; Sci Data 2022, 10.1038/s41597-022-01317-2); Ceder-group text-mined '
                   'synthesis recipes. Each recipe AND each operation inside it is a reified process node: '
                   'recipe -has_step-> step -has_operation/at_temperature/for_duration/in_atmosphere->, '
                   'steps chained by -precedes-. Deterministic md5-based 78% recipe subsample to stay under '
                   'the 2M cap.'),
    },
    "rhea": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'CC-BY-4.0',
        "domains": ['biochemical-reactions', 'enzymology', 'metabolism'],
        "source": ('ftp.expasy.org/databases/rhea release 141 (2026-06-10); Rhea expert-curated reaction '
                   'knowledgebase (Nucleic Acids Res 2022, 10.1093/nar/gkab1016). 18,558 MASTER reactions '
                   'only (the LR/RL/BI direction duplicates are dropped); triples encode reaction '
                   '-has_reactant/has_product-> ChEBI molecules, -catalyzed_by_ec-> EC class, '
                   '-catalyzed_by_protein-> UniProtKB/Swiss-Prot, -is_a-> reaction hierarchy, plus '
                   'KEGG/MetaCyc/Reactome cross-references.'),
    },
    "brenda": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'CC-BY-4.0',
        "domains": ['enzyme-kinetics', 'enzymology', 'biochemistry'],
        "source": ('brenda-enzymes.org/download.php release 2026.1 (brenda_2026_1.txt, EC-organised flat '
                   'file; Nucleic Acids Res 2026, 10.1093/nar/gkaf1113). License CC-BY-4.0 verified live '
                   "2026-07-22; carries a CBD/Nagoya DSI 'Cali Fund' benefit-sharing clause for COMMERCIAL "
                   'users only (not a redistribution restriction). Quantitative kinetics KG: enzyme = EC x '
                   'organism (keyed by UniProt when given); triples encode enzyme -has_ec_number-> EC class,'
                   ' -active_in_organism-> taxon, -catalyzes_reaction-> reaction, '
                   '-has_km_bin/-has_kcat_bin-> log10 global-quartile bins of Km (mM) and '
                   'kcat/turnover-number (1/s). 153,221 Km + 83,299 kcat values over 6,917 EC classes.'),
    },
    "mibig": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'json',
        "license": 'CC-BY-4.0',
        "domains": ['biosynthetic-gene-cluster', 'natural-products', 'genomics'],
        "source": ('MIBiG 4.0 JSON metadata bundle (dl.secondarymetabolites.org/mibig/mibig_json_4.0.tar.gz,'
                   ' 3,013 curated BGC records; Zdouc et al., Nucleic Acids Res 2025, 10.1093/nar/gkae1115).'
                   " License CC-BY-4.0 verified live 2026-07-22 (OUP open-access CC-BY statement + 'no "
                   "access restriction for academic or commercial use' on the MIBiG site). Categorical KG: "
                   'each biosynthetic gene cluster -produces_compound-> compound name, -in_organism-> '
                   'taxon:<ncbi> (REUSES the corpus-wide taxon bridge), -has_biosynthetic_class-> one of 6 '
                   'class values (PKS/NRPS/ribosomal/terpene/saccharide/other), -encodes_gene-> gene '
                   "(namespaced per BGC because MIBiG's contig-ORF gene ids, e.g. ctg1_orf5 recurring in 13 "
                   'clusters, are not the same protein across clusters). No structures or descriptors '
                   'emitted -> orthogonal to lotus/coconut, which are keyed by molecular structure; overlap '
                   'is only compound names + the taxon bridge. 18,599 triples / 16,140 entities / 4 '
                   'relations. All values categorical: no bins, no reified measurements, no trajectory data.'),
        "primary_doi": '10.1093/nar/gkae1115',
    },
    "sky130": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'spice',
        "license": 'Apache-2.0',
        "domains": ['pdk', 'semiconductor-device', 'process-technology'],
        "source": ('github:google/skywater-pdk-libs-sky130_fd_pr (SkyWater SKY130 130nm open PDK; BSIM4 '
                   'model cards + per-corner bin decks in cells/, tech/sky130_fd_pr.tlef layer rules, '
                   'tests/*_results.json measured Vth/R/C baselines; process/device/model/corner/rule '
                   'triples)'),
    },
    "gf180mcu": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv+spice',
        "license": 'Apache-2.0',
        "domains": ['pdk', 'semiconductor-device', 'process-technology'],
        "source": ('github:google/gf180mcu-pdk + globalfoundries-pdk-libs-gf180mcu_fd_pr + '
                   '..._fd_sc_mcu7t5v0 (GlobalFoundries GF180MCU 180nm open PDK; design-manual '
                   'rule/device/model CSV tables, sm141064.ngspice BSIM4 cards, standard-cell CDL netlists +'
                   ' Liberty PVT corners)'),
    },
    "ihp_sg13g2": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'mdm+spice',
        "license": 'Apache-2.0',
        "domains": ['pdk', 'semiconductor-device', 'sige-bicmos'],
        "source": ('github:IHP-GmbH/IHP-Open-PDK (IHP SG13G2 130nm SiGe BiCMOS open PDK; 1535 IC-CAP .mdm '
                   'characterization files, PSP103/VBIC/r3_cmc model libs with .LIB corner sections, KLayout'
                   ' DRC rule JSON + decks, tech LEF layer stack, Liberty PVT corners)'),
    },
    "obelix": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['solid-state-electrolyte', 'ionic-conductivity'],
        "source": ('github:NRC-Mila/OBELiX data/downloads/all.csv (Therrien et al., NRC/Mila); 599 '
                   'hand-verified EXPERIMENTAL room-temperature Li-ion conductivities with matched crystal '
                   'structures (space group, lattice params, Z, ICSD id) and the primary-publication DOI on '
                   'every row. Conductivity binned on physical log decades of S/cm and reified per '
                   "measurement (total vs bulk); 37 '<1E-10' upper bounds flagged rather than dropped. "
                   'Deliberately small (~6.9k triples) -- not padded.'),
    },
    "core_mof": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['mof', 'porosity', 'gas-adsorption'],
        "source": ('zenodo:15055758 CoRE MOF 2024, files ASR/FSR/ION_data_SI_20250204.csv. SI-DERIVED SUBSET'
                   " ONLY (Source=='SI', asserted in code): 2664 MOFs digitised from publication Supporting "
                   'Information. The CSD-derived subset is NOT downloaded or converted (CCDC licensing). '
                   'Zeo++ textural properties (LCD/PLD/ASA/PV/VF/density) on experimental structures + '
                   'ML-PREDICTED heat capacity (reified at 300/350/400 K) and thermal/water/solvent '
                   'stability scores; MOFid-v1 organic linkers emitted as mol:<SMILES> nodes (413 join with '
                   'qmof).'),
    },
    "hopv15": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'txt',
        "license": 'CC-BY-4.0',
        "domains": ['organic-photovoltaics', 'molecules'],
        "source": ('figshare:1610063 v4 (doi:10.6084/m9.figshare.1610063.v4), Harvard Organic Photovoltaics '
                   '2015; 347 usable donor molecules (of 350 blocks) with paired EXPERIMENTAL device data '
                   '(HOMO/LUMO/gaps, PCE, Voc, Jsc, FF) and B3LYP/BP86/M06-2X/PBE0 def2-SVP DFT, '
                   'median-reduced over 4855 conformers; both halves reified as measurement events so the '
                   'experiment-theory calibration survives'),
    },
    "refractiveindex": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'yaml',
        "license": 'CC0-1.0',
        "domains": ['optical-constants', 'photonics'],
        "source": ('refractiveindex.info rii-database-2026-05-24.zip; catalog-nk.yml (3571 of 3576 pages '
                   'usable) -> 2328 materials; tabulated n/k plus dispersion formulas 1-6 evaluated on a log'
                   ' wavelength grid, then median-aggregated per (page, property, wavelength band). '
                   'catalog-n2.yml (nonlinear index n2 + hardness specs) NOT harvested'),
    },
    "raman_od": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'cif',
        "license": 'public-domain (CC0-equivalent)',
        "domains": ['raman-spectra', 'crystals'],
        "source": ('Raman Open Database, solsa.crystallography.net/rod/{ID}.rod; all 1133 entries; raw '
                   'spectra reduced to prominence-picked peak positions binned into vibrational regions, '
                   'with laser/temperature/pressure/instrument conditions on the measurement event. '
                   'Cross-links to the `cod` KG via cryst:<COD id> for 1108 of 1133 entries'),
    },
    "pubchem": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'ttl',
        "license": 'public-domain',
        "domains": ['analytes', 'molecules'],
        "source": 'NCBI ftp pubchem/RDF (slice)',
    },
    "chebi": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'obo',
        "license": 'CC-BY-4.0',
        "domains": ['chem-ontology'],
        "source": 'EBI ftp chebi/ontology',
    },
    "chembl": {
        "share_alike": True,
        "separate_layer": True,
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'ttl',
        "license": 'CC-BY-SA-3.0',
        "domains": ['chem-bioactivity'],
        "source": 'EBI ftp ChEMBL-RDF (slice)',
    },
    "nmrshiftdb": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'sdf',
        "license": 'open-content (nmrshiftdb2)',
        "domains": ['nmr-spectra', 'molecules'],
        "source": ('sourceforge:nmrshiftdb2/data/nmrshiftdb2withsignals.sd (58187 spectra / per-atom '
                   '1H,13C,31P,... assigned shifts; molecule keyed by InChIKey, shifts binned to spectral '
                   'regions)'),
    },
    "qm9": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'sdf+csv',
        "license": 'CC0-1.0',
        "domains": ['quantum-chemistry', 'molecules'],
        "source": ('figshare:10.6084/m9.figshare.c.978904 (Ramakrishnan et al., Sci Data 2014) via '
                   'MoleculeNet gdb9.tar.gz; 133885 GDB-9 molecules at B3LYP/6-31G(2df,p), 19 properties. '
                   '40000 molecules deterministically sampled (seed 20260718); one relaxed geometry per '
                   'molecule (no conformers); thermochemistry reified as temperature-conditioned measurement'
                   ' events'),
    },
    "qm7x": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'hdf5',
        "license": 'CC-BY-4.0',
        "domains": ['quantum-chemistry', 'molecules', 'conformers'],
        "source": ('zenodo:10.5281/zenodo.4288677 (Hoja et al., Sci Data 2021, 10.1038/s41597-021-00812-2); '
                   "8 HDF5 shards / 4.2M structures. EQUILIBRIUM LAYER ONLY: '-opt' conformers, one node per"
                   ' (SMILES, stereoisomer) at its lowest PBE0+MBD energy; DupMols.dat excluded; total '
                   'energy reified per level of theory (PBE0+MBD vs DFTB+MBD)'),
    },
    "transition1x": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'hdf5',
        "license": 'MIT',
        "domains": ['quantum-chemistry', 'reaction-mechanism', 'transition-state'],
        "source": ('figshare:10.6084/m9.figshare.19614657 v4 (Schreiner et al., Sci Data 2022, '
                   '10.1038/s41597-022-01870-w); Transition1x.h5 6.6GB, 10073 organic reactions at '
                   'wB97x/6-31G(d). STATIONARY-POINT LAYER ONLY: reactant/transition_state/product; the '
                   "~9.6M-image NEB paths are dropped. Species keyed by the dataset's own hash so the KG is "
                   'a reaction network; forward/reverse barriers reified by direction; barriers and reaction'
                   ' energies binned on physical eV scales'),
    },
    "qmugs": {
        "share_alike": True,
        "separate_layer": True,
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC-BY-SA-3.0',
        "domains": ['quantum-chemistry', 'drug-like-molecules', 'conformers'],
        "source": ('ETH Research Collection 10.3929/ethz-b-000482129 (Isert et al., Sci Data 2022, '
                   '10.1038/s41597-022-01390-7); summary.csv (2.03GB) from libdrive.ethz.ch share '
                   'X5vOBNSITAG5vzM -- 1992984 conformers / 665911 ChEMBL-27 molecules. MOLECULE LAYER: '
                   'lowest-GFN2-energy conformer per ChEMBL id; 30000 molecules deterministically sampled '
                   '(seed 20260718). Formation energy / dipole / HOMO-LUMO gap reified per level of theory '
                   '(GFN2-xTB vs wB97X-D/def2-SVP). UPSTREAM: chembl (ChEMBL 27). SHARE-ALIKE: derived data '
                   'must stay CC-BY-SA.'),
    },
    "spice": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'hdf5',
        "license": 'CC0-1.0',
        "domains": ['quantum-chemistry', 'peptides', 'conformers'],
        "source": ('zenodo:10.5281/zenodo.8222043 SPICE 1.1.4 (Eastman et al., Sci Data 2023, '
                   '10.1038/s41597-022-01882-6); SPICE-1.1.4.hdf5 16GB, 19238 molecules / ~1.1M '
                   'conformations at wB97M-D3BJ/def2-TZVPPD. MOLECULE LAYER: lowest-dft_total_energy '
                   'conformation per molecule, with conformer count and conformational energy range kept as '
                   'binned features. 11 subsets (dipeptides, solvated amino acids, DES370K, PubChem sets, '
                   'ion pairs). Single level of theory -> no reification.'),
    },
    "tmqm": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'csv+xyz',
        "license": 'MIT',
        "domains": ['organometallic', 'transition-metal-complex', 'quantum-chemistry'],
        "source": ('github:uiocompcat/tmQM 2024 release (Balcells & Skjelstad, JCIM 2020, '
                   '10.1021/acs.jcim.0c01041). 108541 mononuclear TMCs from the 2024 CSD release, GFN2-xTB '
                   'geometries + DFT(TPSSh-D3BJ/def2-SVP) single points. tmQM_y.csv for properties; the '
                   'three tmQM_X*.xyz.gz distilled to their comment lines for '
                   'charge/spin/stoichiometry/metal-node-degree, then deleted. MOLECULAR<->INORGANIC BRIDGE:'
                   ' keeps contains_metal / contains_element into the shared elem: namespace plus '
                   'coordination number, spin state and total charge. NB S=0 for every entry (closed-shell '
                   'singlet by construction), so has_spin_state is constant.'),
    },
    "reddb": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'CC0-1.0',
        "domains": ['redox-flow-battery', 'electrolyte', 'molecules'],
        "source": ('dataverse:10.7910/DVN/F3QFSQ RedDB v2 (Sorkun et al.); RedDBv2_molecule.tab 31618 '
                   'molecules + RedDBv2_reaction.tab 15882 hydrogenation half-reactions. Molecules keyed by '
                   'InChIKey (joinable with somas); half-reactions reified with oxidized/reduced forms, N-H '
                   'vs O-H bond type and binned reaction energy. Redox POTENTIAL deliberately not emitted: '
                   'the released tables carry only raw reaction energy, not the cycle-corrected dG needed to'
                   ' convert it.'),
    },
    "somas": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['solubility', 'molecules'],
        "source": ('figshare:14552697 SOMAS datasetv2.csv (Gao et al., Sci Data 2022); 11692 compounds '
                   'pairing an EXPERIMENTAL aqueous solubility (mg/L, with the measurement temperature and '
                   'literature reference) with DFT and cheminformatic descriptors. Solubility reified as a '
                   'temperature-conditioned measurement and binned on physical mg/L decades; molecules keyed'
                   ' by Standard InChIKey (joinable with reddb); elements parsed from SMILES.'),
    },
    "deep4chem": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['chromophore-photophysics', 'molecules'],
        "source": ("figshare:12045567 v3 (doi:10.6084/m9.figshare.12045567.v3), Deep4Chem 'DB for "
                   "chromophore' from Joung et al. Sci. Data 7, 295 (2020); 20836 dye-solvent records / 6865"
                   ' chromophores / 1363 solvents (SMILES-keyed). Absorption+emission max, Stokes shift, '
                   'PLQY, lifetime, log-epsilon all reified as solvent-conditioned measurement events'),
    },
    "tadf": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['tadf-oled', 'molecules'],
        "source": ('figshare:24004182 v1 (doi:10.6084/m9.figshare.24004182.v1), TADF molecule database '
                   'auto-generated from literature with ChemDataExtractor; 25482 master records -> 21900 '
                   'usable events (emission wavelength, PLQY, singlet-triplet gap, delayed lifetime) reified'
                   ' with host-matrix/phase/experimental-vs-theoretical conditions; subsidiary_database.csv '
                   'used as a name->SMILES lookup'),
        "upstream_dataset_ids": ['figshare:24004182#subsidiary_database.csv'],
    },
    "oc22": {
        "layer": 'near',
        "role": 'source-only',
        "fmt": 'pkl+lmdb',
        "license": 'CC-BY-4.0',
        "domains": ['heterogeneous-catalysis', 'oxide-surface', 'adsorption', 'dft'],
        "source": ('fairchem OC22 (Tran/Lan/Shuaibi et al., ACS Catal. 2023, 10.1021/acscatal.2c05426). '
                   'oc22_metadata.pkl (62331 oxide slab / adsorbate+slab systems: MP bulk_id, miller index, '
                   'ads_symbols, nads, slab_sid) joined to the IS2RE-Total lmdbs (56568 records, 51294 with '
                   'y_relaxed). FINAL-STATE ONLY: one relaxed energy per system, the 9.8M-frame S2EF-Total '
                   'trajectory layer is deliberately not opened. Total energies are extensive so we bin '
                   'y_relaxed/natoms, plus a slab-referenced adsorption energy (E_adslab - E_slab)/nads via '
                   'slab_sid on 31430 systems (NOT gas-phase referenced). MEASURED OVERLAP: 3851/4286 bulk '
                   'ids are Materials Project ids (the other 435 are OC22-generated hypothetical prototypes,'
                   ' e.g. AgAsO4-rutile); no other KG in this corpus carries mat:mp-* except oc20, and oc20 '
                   'n oc22 on mp ids = 0 (metal/alloy vs oxide bulks are disjoint by design). Realized joins'
                   ' are elem:* (57) and class:miller_* (105 with oc20).'),
    },
    "exfor": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'exfor-master',
        "license": 'CC-BY-4.0',
        "domains": ['nuclear-reaction', 'experimental-nuclear-data'],
        "source": ('IAEA EXFOR Master File 2025 (nds.iaea.org/nrdc/exfor-master/exfor-2025/exfor-2025.zip, '
                   '355 MB zip -> 2.2 GB exfor-2025.txt). Experimental nuclear reaction data compiled by the'
                   " NRDC Network; ~25.8k ENTRYs / ~200k SUBENTs. Terms of Use read verbatim: 'The EXFOR "
                   "Master File is distributed under the terms of the CC BY 4.0 license', explicitly "
                   "covering redistribution 'in the original or another form'. The coded REACTION string "
                   "(e.g. '(13-AL-27(N,G)13-AL-28,,SIG)') is PARSED into structured relations (target "
                   'nuclide / incident particle / reaction process / residual nuclide / measured quantity), '
                   'never stored as an opaque string. Measurements reified per (SUBENT, incident-energy '
                   'decade) with facility/detector/method/institute as conditions.'),
        "primary_doi": '10.1016/j.nds.2014.07.065',
    },
    "exomol": {
        "share_alike": True,
        "separate_layer": True,
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'exomol-def',
        "license": 'CC-BY-SA-4.0',
        "domains": ['molecular-linelists', 'spectroscopy'],
        "source": ('ExoMol database master index exomol.com/db/exomol.all (v20260605) plus the per-dataset '
                   '.def metadata files; 102 molecules / 242 isotopologues / 250 line-list datasets. *** '
                   "SHARE-ALIKE: licence page read verbatim -- 'All data in ExoMol is released under the "
                   "Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0) licence'. This "
                   'KG is VIRAL and must ship as a SEPARATE LAYER; do not merge into a non-SA release. *** '
                   'METADATA + BINNED SUMMARY STATISTICS ONLY: the hundreds of millions of individual '
                   'transition lines are deliberately NOT imported. Per isotopologue/dataset we keep mass, '
                   'symmetry group, quantum case, atom composition, InChIKey, CAS, and binned line-count / '
                   'Tmax / max-wavenumber / state-count statistics.'),
        "primary_doi": '10.1016/j.jqsrt.2024.109083',
    },
    "respecth": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'respecth-xml',
        "license": 'CC-BY-4.0',
        "domains": ['combustion-kinetics', 'reaction-kinetics'],
        "source": ('ReSpecTh Kinetics Data repository, OSF mirror osf.io/nbmzv (the elte.hu primary site is '
                   "registration-walled, so the OSF copy is used). OSF node licence field reads 'CC-By "
                   "Attribution 4.0 International'. 3,596 XML files = 443 'direct' rate-coefficient "
                   "determinations + 3,153 'indirect' experiments across 12 fuel families (H2, syngas, NH3, "
                   'methane, methanol, ethanol, butanol, ethylene, pentane and the NOx-doped variants). '
                   'Experiments (ignition delay / laminar flame speed / concentration profile) reified as '
                   'measurement events conditioned on apparatus, temperature, pressure and equivalence '
                   'ratio; species keyed by InChI.'),
        "primary_doi": '10.1016/j.combustflame.2015.06.022',
    },
    "thermoml": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'thermoml-json',
        "license": 'NIST-Open-License',
        "domains": ['thermophysical-properties', 'thermodynamics'],
        "source": ('NIST/TRC ThermoML Data Archive v2020-09-30 '
                   '(data.nist.gov/od/ds/mds2-2422/ThermoML.v2020-09-30.tgz, 189 MB; '
                   'doi:10.18434/mds2-2422). 11,923 JSON files, one per source article DOI, from five '
                   'thermodynamics journals; data coverage ENDS at calendar 2019. Licence '
                   "https://www.nist.gov/open/license read verbatim: NIST grants 'the non-exclusive "
                   'irrevocable and unconditional right to print, publish, prepare derivative works and '
                   "distribute the NIST data, in any medium'. Experimental thermophysical properties "
                   '(density, heat capacity, viscosity, vapour pressure, ...) reified as measurement events '
                   'conditioned on temperature, pressure, phase and experimental method.'),
        "primary_doi": '10.18434/mds2-2422',
    },
    "hepdata": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'hepdata-json',
        "license": 'CC0',
        "domains": ['high-energy-physics', 'collider-observables'],
        "source": ('HEPData (hepdata.net), the CERN/Durham repository of published HEP scattering data. '
                   "Terms of Use read verbatim: 'Unless specified otherwise for selected datasets, all "
                   "metadata and datasets in the HEPData service are made available under the terms of CC0';"
                   ' the per-table `table_license` field is checked and non-CC0 tables are dropped. The '
                   "site's SEARCH and BULK-DOWNLOAD endpoints are Cloudflare-blocked (HTTP 403), so records "
                   'are enumerated via the INSPIRE-HEP API (external_system_identifiers.schema:HEPData, '
                   '10,821 papers) and then fetched one-by-one from the per-record JSON API, which is open. '
                   'Each DATA TABLE is one reified measurement event carrying observable, centre-of-mass '
                   "energy and collaboration; the coded reaction string ('PI- P --> PI0 N') is PARSED into "
                   'beam / target / produced particles rather than stored as an opaque string.'),
        "primary_doi": '10.5281/zenodo.1146041',
    },
    "mdf_osdb": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'jsonl',
        "license": 'CC-BY-4.0',
        "domains": ['zeolite', 'host-guest', 'structure-directing-agent'],
        "source": ('MDF foundry_osdb_v1.1 (10.18126/c5z9-zej7), data/osdb.json 1.7GB JSONL; Schwalbe-Koda et'
                   " al., 'Ab initio control of zeolite synthesis and intergrowth with high-throughput "
                   "simulations'. 112,425 OSDA-in-zeolite DOCKING POSES over 1,194 OSDAs. Each pose is a "
                   'reified event carrying framework, OSDA, loading and five force-field energetics (binding'
                   " per Si / per OSDA, templating, directivity, competition), sextile-binned. 'In "
                   "literature?' becomes a framework--OSDA edge. DISTINCT CAMPAIGN from the registered "
                   '`zeosyn` KG (10.1021/acscentsci.4c00297), which is literature-mined synthesis routes '
                   'with no energetics; they share only the IZA framework-code vocabulary.'),
        "primary_doi": '10.18126/c5z9-zej7',
    },
    "mdf_g4mp2_solv": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'jsonl',
        "license": 'CC-BY-4.0',
        "domains": ['quantum-chemistry', 'solvation', 'thermochemistry'],
        "source": ("MDF foundry_g4mp2_solvation_v1.2 (10.18126/jos5-wj65), g4mp2_data.json; 'DFT Estimates "
                   "of Solvation Energy in Multiple Solvents'. 130,257 molecules; deterministic "
                   'uniform-stride subsample of 55,000 to respect the ~2M cap. UPSTREAM MOLECULE SET IS QM9 '
                   '(dsgdb9nsd_*), so to avoid re-issuing the registered `qm9` KG under a second DOI this KG'
                   ' emits ONLY what QM9 lacks: solvation energies in '
                   'water/ethanol/acetone/acetonitrile/DMSO (reified with `in_solvent`, shared octile bin '
                   'scale so solvents are comparable) plus G4MP2 enthalpy of formation and atomization '
                   'energy. No B3LYP properties.'),
        "primary_doi": '10.18126/jos5-wj65',
        "upstream_dataset_ids": ['qm9'],
    },
    "mdf_semidefects": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['semiconductor-defects', 'charge-transition-levels'],
        "source": ('MDF semiconductor_defectlevels_v1.1 (10.18126/ite0-3iah), paper 10.1063/5.0083877. 2,910'
                   ' rows: 63 impurity species on lattice and interstitial sites of 14 zinc-blende hosts '
                   '(CdTe/CdS/CdSe/CdSeS/CdTeSe + Ga/In/Al-V). Defect is a node; each (charge transition, '
                   'level of theory) is a reified event with from/to charge state and PBE-vs-HSE06 method, '
                   'level binned on 0.25 eV brackets vs the VBM. The one-hot M_*/is_* featurization columns '
                   "are NOT emitted. MDF's cdx_impurity_levels_dft_v1.1 (10.18126/oq93-9asv) was "
                   'deliberately NOT harvested as a 9th KG: 88% of rows here are Cd-chalcogenide hosts, so '
                   'the two releases are one continuing campaign.'),
        "primary_doi": '10.18126/ite0-3iah',
    },
    "mdf_elastic": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['elastic-properties', 'dft-materials'],
        "source": ('MDF elastic_tensor_v1.1 (10.18126/9fg1-528u), paper 10.1038/sdata.2015.9 (de Jong et '
                   'al., Sci Data 2, 150009). 1,181 compounds. Reuss / Voigt / Voigt-Reuss-Hill are three '
                   'AVERAGING SCHEMES of the same modulus, so bulk and shear moduli are reified with '
                   '`used_averaging_scheme` rather than six flat relations; Poisson ratio, anisotropy index '
                   'and cell volume stay plain. Raw 6x6 tensors not emitted. Space group read from the '
                   'integer column, NEVER from the CIF text (the sibling dielectric release ships every CIF '
                   "stamped 'P 1' -- symmetry stripped on write)."),
        "primary_doi": '10.18126/9fg1-528u',
        "upstream_dataset_ids": ['materials-project'],
    },
    "mdf_dielectric": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['dielectric', 'optical-constants', 'dft-materials'],
        "source": ('MDF dielectric_constant_v1.1 (10.18126/racd-go9m), paper 10.1038/sdata.2016.134 '
                   '(Petousis et al., Sci Data 4, 160134). 1,056 compounds, DFPT. Electronic (clamped-ion) '
                   'vs total (ion-relaxed) dielectric constant is a RESPONSE CONDITION, so it is reified '
                   'with `has_response_contribution`. Band gap, refractive index, cell volume and the '
                   'ferroelectric-candidate flag are plain edges. VERIFIED that all 1,056 embedded CIFs '
                   "carry a stripped '_symmetry_space_group_name_H-M P 1'; the integer space_group column is"
                   ' used instead.'),
        "primary_doi": '10.18126/racd-go9m',
        "upstream_dataset_ids": ['materials-project'],
    },
    "mdf_piezo": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['piezoelectric', 'crystal-symmetry', 'dft-materials'],
        "source": ('MDF piezoelectric_tensor_v1.1 (10.18126/p280-xrvg), paper 10.1038/sdata.2015.53 (de Jong'
                   ' et al., Sci Data 2, 150053). 941 NON-CENTROSYMMETRIC compounds -- a different screening'
                   ' set, tensor and paper from mdf_elastic despite the shared first author. Point group is '
                   'a first-class edge because it is the selection rule that permits piezoelectricity at '
                   "all; Hermann-Mauguin symbols are slugged with the bar spelled out ('-4' -> "
                   "point_group_bar4) after '-4' and '4' were caught colliding. eij_max reified with "
                   '`computed_with_method`=DFPT.'),
        "primary_doi": '10.18126/p280-xrvg',
        "upstream_dataset_ids": ['materials-project'],
    },
    "mdf_wolverton_oxides": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['perovskite-oxide', 'formation-energy', 'oxygen-vacancy'],
        "source": ('MDF wolverton_oxides_v1.1 (10.18126/h15n-7wu8), paper 10.1038/sdata.2017.153 (Emery & '
                   'Wolverton, Sci Data 4, 170153). 4,914 ABO3 oxides, lowest-energy distortion of five '
                   'trial polymorphs. A-site and B-site cations are SITE-RESOLVED edges, not just '
                   'contains_element; formation energy, hull distance, PBE gap, moment, volume/atom and '
                   'OXYGEN-VACANCY formation energy on physical brackets. Lattice a/b/c/angles dropped as '
                   'correlated padding. Disjoint from the registered `perovskite` KG (experimental halide '
                   'solar-cell devices).'),
        "primary_doi": '10.18126/h15n-7wu8',
    },
    "mdf_dblperov": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['double-perovskite', 'band-gap', 'dft-materials'],
        "source": ('MDF double_perovskite_bandgap_v1.1 (10.18126/lss6-o5x4), paper 10.1038/srep19375 '
                   "(Pilania et al., Sci Rep 6, 19375). 1,306 A2BB'O6 double perovskites at GLLB-SC "
                   '(functional with derivative discontinuity). Both A cations and both B cations are '
                   'site-resolved edges -- that sublattice assignment IS the dataset. Gap reified with '
                   '`computed_with_functional` so a later HSE/GW recomputation attaches to the same material'
                   ' node. Distinct from mdf_wolverton_oxides (single ABO3, PBE, energetics) and from the '
                   'text-mined `bandgap` KG.'),
        "primary_doi": '10.18126/lss6-o5x4',
    },
    "mc_nlo": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['nonlinear-optics', 'dfpt', 'electronic-structure'],
        "source": ('Materials Cloud Archive record zn7cy-7cs67 (doi:10.24435/materialscloud:wk-qm, published'
                   ' 2025-07-28; OPTIMADE alias 10.24435/materialscloud:1z-pd), Trinquet/Evans/Rignanese, '
                   'arXiv:2504.01526. 2,233 crystals with ABINIT DFPT second-harmonic-generation tensors, '
                   'dielectric tensors, Kurtz-Perry powder coefficients, refractive index and birefringence '
                   'at LDA and (692 of them) HSE scissor-corrected level. Optical response is reified per '
                   'level of theory; the dominant SHG tensor component is emitted in Voigt notation. '
                   'LINEAGE: structures and src_bandgap/src_ehull come from Materials Project (1,099) and '
                   'Alexandria (1,134) and are kept as an explicit has_structure_source edge plus a separate'
                   " 'upstream PBE' calculation event; the optical numbers are this campaign's own."),
        "primary_doi": '10.24435/materialscloud:wk-qm',
        "upstream_dataset_ids": ['materials-project', 'alexandria'],
        "generation_process": 'HT-DFT (DFPT)',
        "extraction_pipeline": 'own parser',
        "retrieved_at": '2026-07-18',
    },
    "mc_topoclass": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'jsonl',
        "license": 'CC-BY-4.0',
        "domains": ['topological-materials', 'classification'],
        "source": ('Materials Cloud Archive record gnv15-27a69 (doi:10.24435/materialscloud:zk-gc, published'
                   " 2025-02-26; OPTIMADE alias 10.24435/materialscloud:m0-zg), He et al., 'Machine learning"
                   " on multiple topological materials datasets'. 35,608 crystals carrying TWO independent "
                   'topological labels side by side -- Materiae DFT classification (TrI/TI/TCI/HSPSM/HSLSM) '
                   'and Topological Quantum Chemistry symmetry-indicator classification '
                   '(LCEBR/ES/ESFD/SEBR/NLC) -- plus which of the two source datasets each entry came from '
                   '(14,231 in both). The agreement/disagreement of two theories on the same crystal is the '
                   'relation semantics no other KG in the corpus has. LINEAGE: structures and both labels '
                   'are upstream (30,486 mp-ids, 24,156 ICSD ids), emitted as explicit xref: nodes.'),
        "primary_doi": '10.24435/materialscloud:zk-gc',
        "upstream_dataset_ids": ['materiae', 'topological-materials-database', 'materials-project', 'icsd'],
        "generation_process": 'HT-DFT (curated/reconciled)',
        "extraction_pipeline": 'own parser',
        "retrieved_at": '2026-07-18',
    },
    "mc_clustermat": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['correlated-electron', 'flat-band', 'cluster-compounds', 'battery-electrode'],
        "source": ('Materials Cloud Archive record j8qkt-5b883 (doi:10.24435/materialscloud:76-n2, published'
                   " 2026-01-12), 'Discovery of correlated electron molecular orbital materials using graph "
                   "representations'. 5,306 crystals decomposed into transition-metal CLUSTERS by the "
                   "authors' own graph algorithm (cluster size, constituent elements, point group, "
                   'intra-cluster bond length, sharing), with flat-band lattice analysis on 864 and '
                   "Materials Project electrode metrics on 470. The record's three CSVs are strict subsets "
                   'joined on material_id (per its own README) and are merged into ONE KG, not counted '
                   'separately. LINEAGE: material_id, hull/formation/gap/magnetization and the electrode '
                   'numbers are Materials Project values; the electrode block is reified with used_method = '
                   'MP battery workflow.'),
        "primary_doi": '10.24435/materialscloud:76-n2',
        "upstream_dataset_ids": ['materials-project', 'icsd'],
        "generation_process": 'HT-DFT + own graph analysis',
        "extraction_pipeline": 'own parser',
        "retrieved_at": '2026-07-18',
    },
    "mc_sssp": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC-BY-4.0',
        "domains": ['pseudopotentials', 'dft-methodology', 'verification'],
        "source": ('Materials Cloud Archive record rcyfm-68h65 (doi:10.24435/materialscloud:f3-ym, published'
                   ' 2023-04-13), Prandini et al., SSSP, paper 10.1038/s41524-018-0127-2. A METHODOLOGY KG, '
                   'not a materials KG: its entities are ELEMENTS, PSEUDOPOTENTIAL FILES and LIBRARY BUILDS.'
                   ' 14 library builds (versions 1.0/1.1.2/1.2.1/1.3.0 x PBE/PBEsol x efficiency/precision) '
                   'x 85-103 elements = 1,262 recommendations of (pseudopotential, wavefunction cutoff, '
                   "charge-density cutoff, dual). License VERIFIED twice: the record's rights field AND the "
                   "record's own LICENSE.txt, whose first line puts the DATA under CC-BY-4.0 while "
                   'individual .UPF FILES carry GPL-2+/GPL-3/CC-BY-SA-4.0 -- no pseudopotential file is '
                   'redistributed here, only the CC-BY-4.0 recommendation metadata. Pseudopotential nodes '
                   'are keyed on MD5, NOT filename: 89 of 259 filenames map to two different MD5s across '
                   'library versions and keying on the name would silently merge distinct files.'),
        "primary_doi": '10.24435/materialscloud:f3-ym',
        "upstream_dataset_ids": ['gbrv', 'sg15', 'pseudo-dojo', 'pslibrary', 'wentzcovitch-rare-earths'],
        "generation_process": 'HT-DFT verification campaign',
        "extraction_pipeline": 'own parser',
        "retrieved_at": '2026-07-18',
    },
    "mc_biomass_ads": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC-BY-4.0',
        "domains": ['heterogeneous-catalysis', 'adsorption', 'biomass-upgrading'],
        "source": ('Materials Cloud Archive record mm9k2-h9a91 (doi:10.24435/materialscloud:kr-m2, published'
                   ' 2024-08-27), NREL / Chemical Catalysis for Bioenergy Consortium. 3,037 VASP PBE-D3(+U) '
                   'adsorption energies of biomass-derived IMPURITIES (HCN, COS, K2O, HCl, KCl, H2S, NH3, '
                   'atomic Zn/Al/K) on 35 metal and metal-oxide surfaces, fully reified: surface + facet + '
                   'termination + supercell + site + coverage + functional hang off the adsorption event. '
                   'All rows are relaxed final states (one per surface/adsorbate/site/coverage); the raw '
                   'VASP trajectories in the 11 GB of per-surface tarballs are not used. One upstream typo '
                   "(bulk name '`') is repaired from the structured elemental_formula and logged at run "
                   'time.'),
        "primary_doi": '10.24435/materialscloud:kr-m2',
        "generation_process": 'HT-DFT',
        "extraction_pipeline": 'own parser',
        "retrieved_at": '2026-07-18',
    },
    "mc_creep": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['nuclear-structural-materials', 'creep', 'mechanical-testing'],
        "source": ('Materials Cloud Archive record s60kq-qg914 (doi:10.24435/materialscloud:99-xr, published'
                   ' 2026-04-28), INL. The only EXPERIMENTAL, literature-curated KG in this batch: 1,413 '
                   'creep tests on nuclear structural alloys (A709, SA508, SA533B, SS316/316H/316L/316LN, '
                   'SS304L, Inconel 600/617, Zircaloy-4) digitised from 50 papers/reports, each row linked '
                   'to its publication node. Tests are reified with applied stress, test temperature, heat '
                   'treatment, specimen geometry and loading mode as conditions, and rupture life / minimum '
                   'creep rate / strain to rupture / reduction of area as outcomes. The Time-Strain creep '
                   'CURVE columns are DROPPED as a pure time series per data_pipeline/README.md section 6.'),
        "primary_doi": '10.24435/materialscloud:99-xr',
        "generation_process": 'experimental (curated from literature)',
        "extraction_pipeline": 'own parser',
        "retrieved_at": '2026-07-18',
    },
    "mc_formed": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['organic-molecules', 'excited-states', 'singlet-fission'],
        "source": ('Materials Cloud Archive record hacw9-yzc96 (doi:10.24435/materialscloud:yn-vz, published'
                   " 2024-07-04), EPFL LCMD, 'Inverse design of singlet fission materials with "
                   "uncertainty-controlled genetic optimization'. FORMED: 116,687 organic molecules with "
                   'TD-DFT vertical excitation manifolds (S1-S5, T1-T5 energies, oscillator strengths, '
                   'electron-hole separations), frontier orbital energies and a 156-column '
                   'functional-group/ring fingerprint. SUBSAMPLED by deterministic uniform stride 2 to '
                   '58,344 molecules (50.0%) to stay under the ~2M per-KG cap. S1/T1/T2 reified per '
                   'electronic state; the singlet-fission driving force (S1-2T1) and the '
                   'triplet-triplet-annihilation channel (T2-2T1) are emitted as derived class edges. NO '
                   'used_method edge: the record does not state the functional/basis for this table and '
                   'inventing one would be fabricated metadata.'),
        "primary_doi": '10.24435/materialscloud:yn-vz',
        "upstream_dataset_ids": ['csd-refcodes'],
        "generation_process": 'HT-DFT (TD-DFT)',
        "extraction_pipeline": 'own parser',
        "retrieved_at": '2026-07-18',
    },
    "oc20": {
        "layer": 'near',
        "role": 'source-only',
        "fmt": 'pkl+lmdb',
        "license": 'CC-BY-4.0',
        "domains": ['heterogeneous-catalysis', 'metal-surface', 'adsorption', 'dft'],
        "source": ('fairchem OC20 (Chanussot et al., ACS Catal. 2021, 10.1021/acscatal.0c04525). '
                   'oc20_data_mapping.pkl (1281041 systems: bulk_mpid, bulk_symbols, ads_symbols/ads_id, '
                   'miller index, top, catalyst class, anomaly flag) joined to the IS2RE lmdbs. FINAL-STATE '
                   'ONLY: y_relaxed is the referenced adsorption energy, one per system; the 133.9M-frame '
                   "S2EF trajectory layer is never downloaded. 199854 systems harvested = 100k/train (OC20's"
                   ' own nested random subset, measured unbiased vs the 640081 train population on '
                   'class/anomaly/adsorbate) + the four 25k val splits (which are OOD by construction and '
                   'enrich held-out adsorbates, e.g. *CH 2.0%->5.6%). MEASURED OVERLAP: mat:mp-* (10138 '
                   'Materials Project ids) intersects NOTHING in the corpus - qmof uses mat:qmof-*, '
                   "jarvis_dft mat:jvasp-*, oqmd mat:oqmd*, and oc22's 3851 mp ids are disjoint from oc20's "
                   '(metal/alloy vs oxide). Realized joins are elem:* (56) and class:chemsys_*/miller_* '
                   'only.'),
    },
    "odac23": {
        "layer": 'near',
        "role": 'source-only',
        "fmt": 'lmdb',
        "license": 'CC-BY-4.0',
        "domains": ['direct-air-capture', 'mof', 'gas-adsorption', 'dft'],
        "source": ('fairchem ODAC23 (Sriram et al., arXiv:2311.00341, 10.48550/arXiv.2311.00341). '
                   'SUBSTITUTED FOR ODAC25: the ODAC25 dataset repo huggingface.co/datasets/facebook/ODAC25 '
                   "is contact-gated (HTTP 401 'Invalid username or password'), which "
                   'data_pipeline/README.md section 6 forbids as registration-walled bulk; ODAC23 is the '
                   'same group/level of theory and is served unauthenticated. SCOPE DIFFERENCE: CO2 and H2O '
                   'only, no N2/O2. IS2RE layer only (809MB), never the 172GB S2EF frame layer; the 166222 '
                   'labelled train+val records are further collapsed to the MOST STABLE y_relaxed per (MOF '
                   'variant, gas loading) = 30906 reified measurements over 8007 variants / 4565 CSD '
                   'refcodes, with the configuration count kept as an explicit edge. Adsorption energy '
                   'binned on PHYSICAL DAC thresholds (chemisorption/physisorption/unbound), not quantiles. '
                   "LINEAGE vs MEASURED OVERLAP: mat:<refcode> is the CSD refcode and ODAC23's frameworks "
                   'come from CoRE MOF, the same upstream as our core_mof KG - yet the measured entity '
                   'intersection with core_mof AND qmof is ZERO by id, by exact text and by 6-letter-token '
                   'match, because core_mof was harvested under an internal naming scheme '
                   '(mat:0000_co_nan_2_asr_1) that discards the refcode and qmof uses content hashes '
                   '(mat:qmof-8a95c27). Shared upstream lineage is NOT entity overlap. Realized join is '
                   'elem:* (70) only; recovering the MOF join needs a refcode crosswalk that no KG here '
                   'currently carries.'),
    },
    "omat24": {
        "layer": 'near',
        "role": 'source-only',
        "fmt": 'aselmdb',
        "license": 'CC-BY-4.0',
        "domains": ['inorganic-materials', 'crystal-structure', 'dft'],
        "source": ('fairchem OMat24 (Barroso-Luque et al., arXiv:2410.12771), structures seeded from '
                   'Alexandria (Schmidt et al., Adv. Mater. 2023, 10.1002/adma.202210788) — hence agm* '
                   'parent ids. ONLY the rattled-relax subdataset is used: the other 10 subdatasets '
                   '(rattled-300/500/1000 and aimd-from-PBE-*) are non-equilibrium snapshots with no relaxed'
                   ' end state, which data_pipeline/README.md section 5 forbids emitting per-frame. val '
                   'split, 95206 optimisation frames collapsed to the minimum-energy frame per parent_id = '
                   '34915 relaxed materials (60291 intermediate frames discarded). AFLOW prototype label is '
                   'element-STRIPPED before use (the raw parent label is 34863-valued over 34915 materials ='
                   ' a fake class); stripped it is 5491-valued, plus Pearson (373), space group (153), '
                   'anonymous formula (993). Energies binned per atom; mp2020-corrected energy absent for '
                   '1079.'),
    },
    "usgs_mrds": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'csv',
        "license": 'public-domain-usgs',
        "domains": ['mineral-deposit', 'economic-geology', 'mineralogy'],
        "source": ('USGS Mineral Resources Data System, mrdata.usgs.gov/mrds/ (bulk mrds-csv.zip, edition '
                   '20160315). 304,632 site records x 46 fields; 152,316 sites retained by uniform stride to'
                   ' stay under the 2M cap. Sites carry commodities (primary/secondary/tertiary), ore and '
                   'gangue minerals, host and associated rock types, deposit type and USGS deposit model, '
                   'development/operation/work status, tectonic setting, and a country/state/county location'
                   ' hierarchy. MRDS is already categorical so only calendar years are binned (discovery / '
                   'first / last production, 25-year edges). Commodity strings are split with a data-derived'
                   " qualifier vocabulary so 'Stone, Crushed/Broken' stays one commodity while 'Gold, "
                   "Silver' splits; mineral and rock lists are plain comma splits (they are alphabetised "
                   'lists). No measurement reification: MRDS asserts unconditional site attributes, not '
                   'condition-dependent values.'),
        "primary_doi": '',
        "generation_process": 'curated',
        "extraction_pipeline": 'own parser (harvest_usgs_mrds.py)',
        "retrieved_at": '2026-07-18',
    },
    "usgs_ngdb": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'csv',
        "license": 'public-domain-usgs',
        "domains": ['geochemistry', 'sediment', 'soil', 'whole-rock-analysis'],
        "source": ('USGS National Geochemical Database -- DISTINCT from usgs_mrds (MRDS = deposits, NGDB = '
                   'laboratory analyses). Three media: sediment '
                   'mrdata.usgs.gov/ngdb/sediment/ngdbsed-csv.zip (335,026 samples / 10.57M best-value '
                   'analyses), soil /ngdb/soil/ngdbsoil-csv.zip (104,181 / 3.68M), rock '
                   '/ngdb/rock/ngdbrock-tab.zip (412,651 samples with chemistry, 8 wide per-method crosstabs'
                   ' melted back to long form). 60,849 samples and 265,087 analyses retained by two uniform '
                   'strides. Measurement events are REIFIED: samp -has_measurement-> meas '
                   '-measured_element-> elem / -used_method-> class:method -has_result_bin-> bin. Censored '
                   'values are handled per the shipped data dictionary -- a negative qvalue is the DETECTION'
                   ' LIMIT, not a concentration, and becomes has_detection_limit_bin + has_censoring. Result'
                   ' bins are quintiles per (analyte, unit) named with real numeric edges.'),
        "primary_doi": '',
        "generation_process": 'experimental',
        "extraction_pipeline": 'own parser (harvest_usgs_ngdb.py)',
        "retrieved_at": '2026-07-18',
    },
    "wqp": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'csv',
        "license": 'public-domain-usgs',
        "domains": ['water-quality', 'hydrology', 'environmental-monitoring'],
        "source": ('Water Quality Portal (waterqualitydata.us), the joint USGS/EPA/NWQMC aggregator of >400M'
                   ' water-quality results from 900+ organizations. Restricted to providers=NWIS '
                   "(ProviderName == 'NWIS', OrganizationIdentifier startswith 'USGS-') only -- the "
                   "STORET/WQX side is deliberately excluded because its 900+ contributing orgs' individual "
                   'redistribution terms are not uniformly stated, whereas USGS-authored data is verified '
                   'U.S. public domain per '
                   'usgs.gov/information-policies-and-instructions/copyrights-and-credits. A frozen '
                   '36-analyte routine water-chemistry panel (nutrients / major ions / trace elements / '
                   'field-bulk properties) over calendar years 2019-2023, national, discrete samples only '
                   "(every 'Field Msr/Obs*' continuous-logger ActivityTypeCode and every "
                   'time-averaged/statistic result is dropped -- data_pipeline/README.md sec. 6). Of the 180'
                   " (analyte, year) result downloads, 173 were used; 7 (pH 2021/2022, 'Temperature, water' "
                   "2019-2022, 'Specific conductance' 2020) are missing because those national-annual "
                   'queries are large enough that waterqualitydata.us itself times out server-side on every '
                   'retry -- documented and skipped rather than forced. 200,729 discrete sampling activities'
                   ' found; uniform stride 70 over ActivityIdentifier keeps 2,868 activities (34,169 '
                   'results) to target a several-hundred-thousand-triple KG rather than the full 2M cap. '
                   'Every result is a REIFIED measurement event (meas: -measures_analyte/measured_in_unit/ha'
                   's_value_bin/has_detection_limit_bin/has_sample_fraction/has_speciation/used_method/has_r'
                   'esult_status/analyzed_by_lab/has_usgs_pcode->); the sample itself is a first-class node '
                   '(samp: '
                   '-has_activity_type/sampled_medium/collected_by_method/under_hydrologic_condition->); '
                   'sites carry HUC8/state/county/aquifer and well-depth/drainage-area/elevation bins. '
                   'Result and detection-limit values are QUANTILE-binned per (analyte, unit) -- fixed edges'
                   " are not meaningful across the panel's ~6 orders of magnitude (pH to trace metals). "
                   'Degree-1 Class nodes (near-free-text fields like AquiferName/LaboratoryName) are pruned '
                   'post-assembly.'),
        "primary_doi": '',
        "generation_process": 'experimental',
        "extraction_pipeline": 'own parser (harvest_wqp.py)',
        "retrieved_at": '2026-07-19',
    },
    "macrostrat": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC-BY-4.0',
        "domains": ['stratigraphy', 'geochronology', 'lithology', 'deep-time'],
        "source": ('Macrostrat v2 API, macrostrat.org/api/v2 (no key). Paper 10.1029/2018GC007467 (Peters, '
                   'Husson & Czaplewski 2018). 129,304 stratigraphic units in 3,462 columns across 12 '
                   "projects (project_id=14 'core' EXCLUDED -- it re-packages the others and would duplicate"
                   ' 39,338 units). Encodes stratigraphic architecture -- unit-in-column/section, `overlies`'
                   ' superposition, lithology, depositional environment, economic attribute, top/bottom '
                   'chronostratigraphic interval, stratigraphic name, thickness bin -- plus the '
                   'controlled-vocabulary taxonomy (lith -> lith type -> lith class, same for environments '
                   'and econs). Geochemical / geochronological measurements are REIFIED with property, '
                   'analysed phase and method as first-class nodes; 108,855 of 1,088,544 measurement groups '
                   'retained by uniform stride. Value bins are quintiles per (property, unit). NB '
                   "Macrostrat's measurement layer partly cites mrdata.usgs.gov/ngdb/rock/, so it overlaps "
                   'usgs_ngdb at the sample level; the graph structures are disjoint.'),
        "primary_doi": '10.1029/2018GC007467',
        "generation_process": 'curated',
        "extraction_pipeline": 'own parser (harvest_macrostrat.py)',
        "retrieved_at": '2026-07-18',
    },
    "exoplanet": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'xml',
        "license": 'MIT',
        "domains": ['astronomy', 'exoplanets', 'stellar-astrophysics'],
        "source": ('Open Exoplanet Catalogue, github.com/OpenExoplanetCatalogue/open_exoplanet_catalogue '
                   "(master tarball), one XML file per planetary system validated against the repo's "
                   'oec.xsd. 7,019 systems / 7,239 stars / 9,239 planets -> 145,130 triples. Encodes the '
                   'system TREE (system > binary > star > planet) plus constellation, spectral type and '
                   'derived spectral class, discovery method, catalogue-list membership, transiting flag, '
                   'and quintile-binned mass / radius / orbital period / semimajoraxis / eccentricity / '
                   'inclination / temperature / metallicity / age / distance / 7-band photometry. NOT '
                   'reified: OEC records one adopted unconditional value per (object, property) with no '
                   'per-value method or observing condition, so data_pipeline/README.md section 4 permits '
                   'plain triples. DEDUP: 16 filenames occur in both systems/ and systems_kepler/ with '
                   'DIFFERENT md5s; the systems/ copy wins and the count is asserted, else 16 systems would '
                   "be double-counted. LICENSE: MIT, verbatim in the repo README ('The database is licensed "
                   "under an MIT license'). CHOSEN OVER the NASA Exoplanet Archive (no explicit licence "
                   'grant) and Gaia (non-commercial); note OEC itself imports non-time-critical rows from '
                   'the NASA archive, so it is partly a re-publication of it.'),
        "primary_doi": '',
        "upstream_dataset_ids": ['NASA Exoplanet Archive (partial, via oec_continuity)'],
        "generation_process": 'curated',
        "extraction_pipeline": 'own parser (harvest_exoplanet.py)',
        "retrieved_at": '2026-07-18',
    },
    "gwosc": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC-BY-4.0',
        "domains": ['gravitational-wave-astronomy', 'astrophysics', 'compact-binaries'],
        "source": ('Gravitational Wave Open Science Center v2 API, gwosc.org/api/v2 (no key). 671 event '
                   'versions / 433 distinct events across 17 catalogues and 10 observing runs -> 107,278 '
                   'triples. STRAIN TIME SERIES ARE DELIBERATELY EXCLUDED per data_pipeline/README.md '
                   'section 6 -- no h(t) file is downloaded or read; the only thing taken from the strain '
                   'layer is the discrete `detectors` membership fact on event metadata. Content is event '
                   'metadata plus posterior SUMMARIES. Parameter estimates are REIFIED two levels deep '
                   'because the same event has disagreeing values from cWB, gstlal, PyCBC and several PE '
                   'runs on different waveform families: version -> has_analysis -> pe: node (pipeline, '
                   'pipeline type, waveform family, preferred flag) -> has_measurement -> meas: node '
                   '(measures_property, has_value_bin, has_uncertainty_bin, upper/lower-limit flag). 23,434 '
                   'reified estimates. Value bins are quintiles per (parameter, unit); uncertainty is binned'
                   ' as a RELATIVE uncertainty by quintile per parameter. Observing run is resolved by '
                   'testing event GPS against gps_start/gps_end read from /api/v2/runs, not hard-coded. '
                   "LICENSE: CC BY 4.0, per gwosc.org/acknowledgement/ 'Data from this web site are licensed"
                   " under a Creative Commons Attribution 4.0 International License.'"),
        "primary_doi": '',
        "upstream_dataset_ids": ['GWTC-1', 'GWTC-2', 'GWTC-2.1', 'GWTC-3', 'GWTC-4', 'GWTC-5', 'IAS-O3a', 'O3/O4 discovery papers'],
        "generation_process": 'experimental',
        "extraction_pipeline": 'own parser (harvest_gwosc.py)',
        "retrieved_at": '2026-07-18',
    },
    "ambench": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'xml',
        "license": 'public-domain-nist-17usc105',
        "domains": ['additive-manufacturing', 'metals-processing', 'microstructure', 'mechanical-testing'],
        "source": ('NIST AM Bench measurements metadata catalog, ambench2022.nist.gov (a NIST MDCS/CDCS '
                   'instance), harvested through the ANONYMOUS POST /rest/data/query/ endpoint -- 1,029 '
                   'curated XML documents (980 AMDoc + 49 AMBlob skipped) against the AM Bench 2022 schema '
                   'doi:10.18434/mds2-2933 -> 19,641 triples / 39 relations. Additive manufacturing was a '
                   'declared blank area in this corpus. Encodes the PROCESS -> STRUCTURE -> PROPERTY chain: '
                   'PBF-LB build processes with build machine, facility, atmosphere, substrate and binned '
                   'substrate temperature; laser power / scan speed / beam spot size / layer count binned on'
                   ' the COMPONENT process (one build runs several components at different settings, so the '
                   'setting is a node, never part of a relation id); specimens with source material, part_of'
                   ' hierarchy, condition, purpose and benchmark; materials and powders with supplier and '
                   'atomization; and REIFIED measurements (technique, measured quantity, instrument, '
                   'specimen) whose instrument settings are first-class cond: nodes carrying '
                   'condition_property + has_value_bin. Elemental composition is reified per constituent to '
                   "elem: nodes with mass fraction bins. materialClass is expanded from its '; '-delimited "
                   'string into a real is_subclass_of hierarchy, emitted ONCE under a vocabulary provenance '
                   '(macrostrat precedent) rather than restated by each of the 476 documents that mention '
                   "it. Cross-document links resolve through the catalog's own PID system; unresolvable PIDs"
                   ' are dropped, not stubbed. The overloaded <location> field is filtered to shared '
                   'facilities: 98 single-use per-specimen storage-slot codes would otherwise have been '
                   'degree-1 Class nodes making up ~31%% of the class vocabulary. NOT HARVESTED: raw '
                   'payloads (stress-strain traces, thermography stacks, XCT volumes) are time series barred'
                   ' by data_pipeline/README.md section 6, and the ~7 challenge answer-key spreadsheets '
                   'holding the headline property numbers have bespoke per-file layouts with no shared '
                   'schema, so the terminal property VALUE is represented by the property CLASS '
                   '(measures_quantity) rather than a fabricated bin. Adaptive quantile bins (q = min(5, '
                   'max(2, n//4)), >= 12 values) because this is a small densely-curated benchmark corpus --'
                   " the sibling harvests' fixed 50-value quintile rule would have discarded laser power and"
                   ' scan speed. LICENSE: AM Bench is NOT NIST Standard Reference Data (SRD is copyrighted '
                   'under 15 U.S.C. 290e and is excluded from this corpus); it is a NIST Public Data '
                   'Repository publication whose per-DOI NERDm `license` field reads '
                   "https://www.nist.gov/open/license, which states 'Data/works created by NIST employees "
                   'that are not covered by the Standard Reference Data Act are subject to 17 U.S.C. section'
                   " 105 and generally are not subject to copyright protection within the United States.' "
                   'Verified per-DOI, not assumed from the domain.'),
        "primary_doi": '10.18434/mds2-2933',
        "upstream_dataset_ids": [('NIST PDR AM Bench records (mds2-2525, mds2-2587, mds2-2588, mds2-2607, mds2-2617, '
                                 'mds2-2618, mds2-2681, mds2-2692, mds2-2711, mds2-2712, mds2-2715, mds2-2716, mds2-2718, '
                                 'mds2-2760, mds2-2765, mds2-2767, mds2-2768, mds2-2775, mds2-3052, and others)')],
        "generation_process": 'experimental',
        "extraction_pipeline": 'own parser (harvest_ambench.py)',
        "retrieved_at": '2026-07-18',
    },
    "georoc": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-SA-4.0',
        "share_alike": True,
        "separate_layer": True,
        "domains": ['igneous-geochemistry', 'petrology', 'isotope-geochemistry'],
        "source": ('GEOROC Compilation: Rock Types, doi:10.25625/2JETOA, via the Goettingen Research Online '
                   'Dataverse API (data.goettingen-research-online.de/api). 90 CSVs / 373 MB, one per '
                   'igneous rock type; 369,784 distinct samples x up to 172 analyte columns, of which 46,223'
                   ' samples and 459,592 analyses are retained by two uniform strides. year/doi come from '
                   "each sample's OWN cited reference, parsed out of the CSV reference footer (16,775 "
                   'references) and joined through the CITATIONS column -- a real per-reference DOI lands on'
                   ' 92% of triples; the rest fall back to the compilation DOI. NB the legacy index '
                   'georoc.eu/georoc/precompiled/ is a PHP error page -- the Dataverse API is the live '
                   "route. Samples carry GEOROC's ' / '-delimited locality hierarchy as chained "
                   'part_of_location edges, tectonic setting, rock name/class/texture, material, mineral, '
                   'alteration, land-or-sea, and log age / elevation bins. Analyses are REIFIED '
                   '(has_measurement -> measured_element / measured_analyte -> has_result_bin, quintiles per'
                   ' (analyte, unit)). NO used_method edge: the Rock Types compilation has no method column,'
                   ' and the METHOD field in the separate Sample Metadata compilation (doi:10.25625/4EZ7ID) '
                   'is a per-sample semicolon list that cannot be resolved to an individual analyte without '
                   'guessing. LICENSE: CC BY-SA 4.0 -- SHARE-ALIKE, ships as its own layer.'),
        "primary_doi": '10.25625/2JETOA',
        "generation_process": 'curated',
        "extraction_pipeline": 'own parser (harvest_georoc.py)',
        "retrieved_at": '2026-07-18',
    },
    "hetionet": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'CC0',
        "domains": ['biomedical'],
        "source": 'github:hetio/hetionet',
    },
    "primekg": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'Dataverse',
        "domains": ['biomedical-2'],
        "source": 'dataverse:10.7910/DVN/IXA7BM',
    },
    "lotus": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "domains": ['natural-products', 'chemotaxonomy'],
        "source": ('LOTUS Initiative frozen dataset, zenodo record 19360665 (concept DOI '
                   '10.5281/zenodo.5794106), release 2026-04-13. 674,422 (structure, organism, reference) '
                   'rows -> 544,201 DISTINCT (structure, organism) occurrences over 227,316 structures and '
                   '37,468 organisms; references are collapsed into the doi column rather than becoming '
                   'nodes. Triples: found_in_organism plus NPClassifier (pathway/superclass/class) and '
                   'ClassyFire chemical taxonomy, contains_element from the molecular formula (C and H '
                   "skipped), fixed-edge exact-mass and xlogp bins, and the organism's Open Tree of Life "
                   'lineage as has_parent_taxon chains. Descriptors are structure-derived and unconditional,'
                   ' so NO measurement events are reified. 2.19M triples capped to 1.90M by a uniform '
                   "keyed-hash EDGE subsample (seed 'lotus'). LICENSE: metadata.license.id = 'cc-by-4.0' "
                   'from the Zenodo REST API. NB the project describes its data as CC0 (mirrored from '
                   'Wikidata); the stricter machine-readable Zenodo statement is what is recorded here. Both'
                   ' permitted.'),
        "primary_doi": '10.7554/eLife.70780',
        "upstream_dataset_ids": ['wikidata', 'zenodo:19360665'],
        "generation_process": 'curated (literature-referenced, from Wikidata)',
        "extraction_pipeline": 'own parser (harvest_lotus.py)',
        "retrieved_at": '2026-07-18',
    },
    "coconut": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC0',
        "domains": ['natural-products', 'chemical-scaffold'],
        "source": ('COCONUT 2.0 (COlleCtion of Open NatUral producTs), release 2026-07, '
                   'coconut_csv-07-2026.csv from coconut.s3.uni-jena.de/prod/downloads/2026-07/. 738,827 '
                   'curated natural products; a uniform keyed-hash MOLECULE subsample (KEEP_FRACTION=0.230, '
                   "seed 'coconut') retains 170,315 molecules with their COMPLETE records -> 1.83M triples. "
                   'Molecule-level rather than edge-level subsampling because the 4x overshoot would '
                   'otherwise leave every molecule with a punctured record. Triples: found_in_organism, '
                   'has_scaffold (Murcko framework), ClassyFire class, NPClassifier pathway/class, '
                   'contains_element, sugar content, and fixed-edge molecular-weight / alogp / NP-likeness '
                   'bins. Scaffold ids are a sha1 of the framework SMILES, NOT a slug -- slugging SMILES '
                   'strips the characters that carry the structure and silently merges scaffolds. LICENSE: '
                   "quoted verbatim from coconut.naturalproducts.net/about -- 'COCONUT infrastucture code is"
                   ' licensed under the MIT license. Complete curated dataset is available for download '
                   "under CC0 License.'"),
        "primary_doi": '10.1093/nar/gkae1063',
        "upstream_dataset_ids": ['lotus', 'supernatural-ii', 'interbioscreen', 'and ~6,300 further source collections'],
        "generation_process": 'curated (aggregated from source collections)',
        "extraction_pipeline": 'own parser (harvest_coconut.py)',
        "retrieved_at": '2026-07-18',
    },
    "epa_dsstox": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'sdf',
        "license": 'CC-BY-4.0',
        "domains": ['physicochemical', 'environmental-fate'],
        "source": ('Curated EXPERIMENTAL physicochemical / environmental-fate measurements on EPA DSSTox '
                   "substances, as published in the OPERA model paper's Additional file 1 "
                   '(doi:10.6084/m9.figshare.5965738, 13321_2018_263_MOESM1_ESM.zip). 13 endpoints (LogP, '
                   'MP, BP, VP, WS, HL, KOA, KOC, BCF, BioHL, KM, AOH, ready biodegradability), 39,783 '
                   'measurements over 22,688 DTXSID substances -> 206,149 triples. Measurement events are '
                   'REIFIED: WS and AOH carry a real, varying temperature condition (20-30 C), so conditions'
                   ' live on meas: nodes, never in relation ids. Value bins are fixed decade / round-degree '
                   'edges. Chemical nodes are mol:dtxsid_* -- the SAME id scheme as epa_toxcast and '
                   'epa_ecotox, so the three EPA KGs join on a real key. NOT the 22.3 GB bulk DSSTox dump, '
                   "which would dwarf the corpus. LICENSE: figshare API license = {'name': 'CC BY + CC0'} on"
                   " 5965738; EPA's own DSSTox deposition (5588566) is stamped CC0."),
        "primary_doi": '10.1186/s13321-018-0263-1',
        "upstream_dataset_ids": ['epa-dsstox', 'figshare:5965738'],
        "generation_process": 'experimental (curated from primary literature)',
        "extraction_pipeline": 'own parser (harvest_epa_dsstox.py)',
        "retrieved_at": '2026-07-18',
    },
    "epa_toxcast": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC0',
        "domains": ['in-vitro-toxicology', 'high-throughput-screening'],
        "source": ('EPA ToxCast / Tox21 invitrodb v4.3 (AUG2024) summary distribution: mc5-6 winning model '
                   'fits (3,527,285 results, 9,800 chemicals x 1,583 assay endpoints) plus assay annotations'
                   ' and endpoint->gene target mappings, from epa.figshare 6062623 via '
                   'clowder.edap-cluster.com. Uses ONLY the mc5/mc6 WINNING model fit -- the mc4 '
                   'all-candidate fits (7.7 GB) are the fabricated-redundancy trap. All 338,630 actives kept'
                   ' plus a uniform keyed-hash 4.7% sample of the 3.18M inactives (149,214) so the negative '
                   'class survives without dominating -- class balance is ENGINEERED, not natural. 1.82M '
                   'triples. Results are REIFIED; assay context (organism, tissue, cell line, target family,'
                   ' detection technology, timepoint bin) hangs off the assay node. AC50 binned on '
                   'micromolar decades. NB gene ids carry the NCBI taxon (gene:esr1_tax9606) because symbols'
                   ' are not unique across species -- the injectivity assert caught 41 such collisions. '
                   "LICENSE: figshare API license = {'value': 2, 'name': 'CC0'} on article 6062623."),
        "primary_doi": '10.3389/ftox.2023.1275980',
        "upstream_dataset_ids": ['epa-invitrodb-v4.3', 'figshare:6062623', 'epa-dsstox'],
        "generation_process": 'experimental (in-vitro HTS, tcpl-processed)',
        "extraction_pipeline": 'own parser (harvest_epa_toxcast.py)',
        "retrieved_at": '2026-07-18',
    },
    "globi": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'CC-BY-4.0 (aggregate) + per-upstream-dataset screen',
        "license_screened": True,
        "domains": ['species-interaction', 'ecology'],
        "source": ('Global Biotic Interactions (GloBI) snapshot 2026-07-18, '
                   'depot.globalbioticinteractions.org .../tsv/interactions.tsv.gz (25,590,274 records, 92 '
                   "columns) over 451 upstream datasets. GloBI's own README licenses the AGGREGATE "
                   'CC-BY-4.0, but datasets.tsv.gz ships ONE column (namespace) and no license field, so the'
                   ' aggregate license cannot be assumed to cover a CC-BY-NC contributor. Every upstream '
                   'namespace was screened independently (globi_license_screen.py -> '
                   'raw/globi/namespace_licenses.tsv) against globi.json, a referenced Zenodo record, a repo'
                   ' LICENSE file, or the ChecklistBank API; 52/451 namespaces resolved to a permitted '
                   'license (25 CC0, 18 CC-BY, 9 MIT) and only those rows were kept -- 1,218,704 of '
                   '25,590,274 rows (4.8%). The other 95.2% are EXCLUDED for lack of a positively verifiable'
                   ' license, fail-closed. Size here is therefore bounded by LICENSING, not by the 2M cap. '
                   'Observations are deduplicated to distinct (taxon, interaction, taxon) facts carrying an '
                   "observation count and the earliest supporting year; interaction types are GloBI's "
                   'RO-aligned vocabulary, snake_cased, with the RO id kept in provenance. Taxon nodes are '
                   'spec:<slugged scientific name>, matching lotus/coconut/epa_ecotox.'),
        "primary_doi": '10.1016/j.ecoinf.2014.08.005',
        "upstream_dataset_ids": ['451 GloBI namespaces; 52 permitted, see data/raw/globi/namespace_licenses.tsv'],
        "generation_process": 'curated (aggregated observation records)',
        "extraction_pipeline": 'own parser (harvest_globi.py + globi_license_screen.py)',
        "retrieved_at": '2026-07-18',
    },
    "reactome": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'biopax-owl',
        "license": 'CC0',
        "domains": ['pathway', 'reaction', 'systems-biology'],
        "source": ('Reactome release 97 (https://reactome.org, version confirmed live via '
                   'ContentService/data/database/version and by the BioPAX xml:base .../biopax/97/48887#). '
                   'Built from BioPAX Level 3 (download/current/biopax.zip -> Homo_sapiens.owl, 333 MB) plus'
                   ' the curated (TAS) rows of UniProt2Reactome.txt and ChEBI2Reactome.txt. 490,932 triples '
                   '/ 139,743 entities / 24 relations over 2,883 pathways, 16,107 reactions, 16,542 '
                   'complexes and 42,131 protein entities. The triples encode pathway STRUCTURE, not flat '
                   'annotation: pathway hierarchy (part_of_pathway), reaction membership (in_pathway), '
                   'reaction ordering (precedes), and reaction mechanism with DIRECTIONALITY PRESERVED -- '
                   'has_input vs has_output are separate relations taken from the BioPAX left/right sides, '
                   'which are true substrate/product sides because all 16,079 BiochemicalReactions declare '
                   'conversionDirection = LEFT-TO-RIGHT. Regulation is split by sign (catalyzed_by / '
                   'activated_by / inhibited_by) and complexes are decomposed (has_component / has_member). '
                   'Physical entities are kept at INSTANCE level and grounded to shared reference nodes '
                   '(has_protein_reference -> prot:<uniprot>, has_chemical_reference -> mol:chebi_<n>), '
                   'spelled to match harvest_rhea.py so the two KGs share a namespace; collapsing to the '
                   "reference would have destroyed the 838 transport reactions, whose content is 'same "
                   "molecule, different compartment'. SPECIES: Homo sapiens only, and this is "
                   'evidence-based, not convenience -- Reactome curates human and projects the other 14 '
                   "BioPAX species by orthology (Plasmodium_falciparum.owl carries 1,624 'computationally "
                   "inferred from an event demonstrated in another species' comments against 966 reactions; "
                   'Homo_sapiens.owl carries 0), so the other species are near-duplicate copies. The KG is '
                   'still multi-organism (46 species nodes) because Reactome curates host-pathogen biology '
                   'inside the human pathway set. NO subsampling: the full curated human conversion is under'
                   ' the 2M cap, so every curated human event in release 97 is present. NO binning and NO '
                   'reified measurement events -- the public BioPAX layer carries no continuous quantities '
                   '(no rate constants, concentrations or affinities); the only numeric fields are '
                   'stoichiometric coefficients and sequence coordinates, neither of which is a measurement.'
                   " year comes from the earliest genuine bp:year on each event's own PublicationXrefs; doi "
                   "is '' on every row because Reactome's references are PubMed ids and ISBNs only, never "
                   'DOIs.'),
        "primary_doi": '10.1093/nar/gkad1025',
        "upstream_dataset_ids": ['reactome-biopax-v97', 'uniprot', 'chebi', 'go', 'doid', 'ncbi-taxonomy', 'pubmed'],
        "generation_process": 'curated (expert-authored, peer-reviewed)',
        "extraction_pipeline": 'own parser (harvest_reactome.py)',
        "retrieved_at": '2026-07-18',
    },
    "nmrexp": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'parquet',
        "license": 'CC-BY-4.0',
        "domains": ['nmr-spectra', 'molecules', 'text-mined-literature'],
        "source": ('NMRexp (Wang Jun-Jie & Zhu Rong), Zenodo record 17296666, doi:10.5281/zenodo.17296666, '
                   'published 2025-10-09. 3,372,987 experimental NMR records for 6 nuclei '
                   '(1H/13C/19F/31P/29Si/11B) text-mined from ~200,000 Supporting-Information PDFs published'
                   " 2010-2024. License VERIFIED from the Zenodo API record: metadata.license = {'id': "
                   "'cc-by-4.0'}. INDEPENDENT of the corpus's `nmrshiftdb`: that is a 58k hand-curated "
                   'community library, this is a literature-scale extraction pipeline -- different '
                   'generation process, different provenance unit (a published paper, not a submitted '
                   'spectrum), no shared record ids. Subsampled to 105,386 spectra (from 3.37M) STRATIFIED '
                   'BY NUCLEUS with per-nucleus caps, so 29Si (2,386) is kept whole rather than thinned to '
                   '~95 by a flat sample; within each nucleus the kept rows are numpy.linspace over ORIGINAL'
                   ' file order (deterministic, uniform, never a head slice). Every spectrum is a REIFIED '
                   'measurement event carrying nucleus, solvent, spectrometer field and peak list, so no '
                   'condition is baked into a relation id. Shifts binned into standard per-nucleus '
                   'chemical-shift regions (alkyl/olefinic/aromatic/carbonyl...), NOT quantiles. '
                   'Spectrometer frequency converted to 1H-EQUIVALENT frequency before binning, so a 13C '
                   'spectrum at 101 MHz and a 19F spectrum at 376 MHz correctly land on the same 400 MHz '
                   'magnet. Molecules keyed by RDKit InChIKey, which merged 938 sets of alternative SMILES '
                   "spellings of the same molecule. year is '' on every row: NMRexp ships no year column and"
                   ' inventing one from the DOI would be fabrication -- a Crossref backfill over the 104,671'
                   ' source DOIs can add it later.'),
        "primary_doi": '10.5281/zenodo.17296666',
        "upstream_dataset_ids": ['zenodo-17296666:NMRexp_10to24_1_1004.parquet'],
        "generation_process": 'text-mined (Supporting-Information PDFs, 2010-2024)',
        "extraction_pipeline": ("upstream: authors' own SI parser (NMRexp_10to24_1_0811.py); ours: own parser "
                                '(harvest_nmrexp.py) + RDKit'),
        "retrieved_at": '2026-07-18',
    },
    "openkim": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'json',
        "license": ('mixed open, verified per item: BSD-3-Clause 755 / CDDL-1.0 386 / LGPL-2.1 171 / '
                    'public-domain 122 / GPL-2.0 57 / MIT 12 / GPL-3.0 3 / MPL-2.0 1 / Apache-2.0 1'),
        "license_copyleft_layer": True,
        "domains": ['interatomic-potentials', 'simulation-methodology', 'model-verification'],
        "source": ('OpenKIM, the Knowledgebase of Interatomic Models (https://query.openkim.org/api public '
                   'MongoDB; item pages https://openkim.org/id/<extended-id>). A METHODOLOGY / '
                   'SOFTWARE-VERIFICATION KG, not a materials KG: entities are INTERATOMIC MODELS (1,315), '
                   'SIMULATOR MODELS (116), MODEL DRIVERS (40), TESTS (120,908), TEST DRIVERS (24), '
                   'VERIFICATION CHECKS (13), PROPERTY DEFINITIONS (43), AFLOW CRYSTAL PROTOTYPES (12,987) '
                   'and PUBLICATIONS. Relations are epistemic (tested_by, computes_property, '
                   'passes_verification, fails_verification, errors_on_test, built_on_model_driver), not '
                   'physical. 64,736 model-test runs, 6,666 reified verification results carrying the '
                   "check's own pass/fail or A-F grade, 15,433 model-test error edges. NO numeric property "
                   "value and NO 'rd' Reference Data item is imported: 73,289 of OpenKIM's 135,201 rd items "
                   'are verbatim Materials Project copies carried with citation-only attribution and no '
                   'license assertion, so importing them would both duplicate third-party material facts and'
                   ' redistribute MP content under an unverified license. License read PER ITEM from each '
                   "item's own LICENSE file (no license field exists in the API); 1 item EXCLUDED for a "
                   'non-commercial clause (MO_971738391444_001) and 10 EXCLUDED for shipping no LICENSE file'
                   ' at all. Every kept item carries its license into the graph as has_license, so the '
                   '618-item copyleft layer (CDDL/LGPL/GPL/MPL) is separable with one filter; '
                   'harvest_openkim.PERMISSIVE_ONLY=True drops it at build time.'),
        "primary_doi": '10.1007/s11837-011-0102-6',
        "upstream_dataset_ids": ['openkim-repository-2026-07-18'],
        "generation_process": 'curated repository + automated simulation pipeline',
        "extraction_pipeline": 'own parser (harvest_openkim.py)',
        "retrieved_at": '2026-07-18',
    },
    "mona": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC-BY-4.0 (MoNA default) + CC0 + CC-BY-SA, screened per record',
        "license_copyleft_layer": True,
        "domains": ['mass-spectrometry', 'metabolomics', 'chemical-classification'],
        "source": ('MassBank of North America (MoNA), Fiehn Lab, UC Davis '
                   '(https://mona.fiehnlab.ucdavis.edu). EXPERIMENTAL SPECTRA ONLY: MoNA holds 2,380,172 '
                   'spectra of which 1,844,353 are in-silico (mostly LipidBlast); we consume the predefined '
                   "export whose query is literally not(exists(tags.text in ('In-Silico'))) -- 541,707 "
                   'records, export id 19a23fd5-4e06-4122-ae9d-169198ee9794. Verified 0/541,707 carry the '
                   "In-Silico tag, and the one predicted library that slipped through untagged ('Predicted "
                   "GCMS EI Spectral Library', 10,089 spectra) is EXCLUDED by name. Every retained spectrum "
                   "asserts has_spectrum_origin -> class:experimental_spectrum. License read from MoNA's own"
                   " licensing page ('The content of the MoNA database is licensed under CC BY 4.0 by "
                   "default') BUT MoNA re-hosts third-party libraries carrying their own per-record license "
                   'field, so 26,952 NC/ND records (CC BY-NC-SA 20,133, CC BY-NC 3,792, CC BY-SA NC 1,562, '
                   'CC-BY-NC-SA-4.0 1,316, CC BY-NC-ND 149) are EXCLUDED per data_pipeline/README.md section'
                   ' 6. The retained CC-BY-SA rows are separable: every spectrum carries has_license. '
                   'Spectra are REIFIED measurement events (instrument type, ionization mode, MS level, '
                   'adduct, collision energy, precursor m/z, peak count, base peak, spectral entropy, '
                   'library, license); molecules are keyed by InChIKey. 110,020 spectra over 22,049 '
                   'molecules after a deterministic blake2b(spectrum_id) subsample at KEEP_RATE=0.235.'),
        "primary_doi": '',
        "upstream_dataset_ids": ['mona-experimental-export-2026-04-14'],
        "generation_process": 'experimental (aggregated instrument spectra)',
        "extraction_pipeline": 'own parser (harvest_mona.py, streaming ijson)',
        "retrieved_at": '2026-07-18',
    },
    "ani1x": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'hdf5',
        "license": 'CC0-1.0',
        "domains": ['quantum-chemistry', 'conformers', 'molecular-energetics'],
        "source": ('ANI-1x dataset release (Smith et al., Sci. Data 7, 134 (2020)); figshare 10047041, '
                   'ani1x-release.h5 (5.59 GB, md5 98090dd6679106da861f52bed825ffb7). License read from the '
                   "figshare REST API: license.name == 'CC0'. CONFORMER AGGREGATION: the HDF5 is keyed by "
                   'MOLECULAR FORMULA (3,114 groups), not by molecule, and holds 4,956,005 conformers of '
                   'chemically distinct isomers pooled per formula. The molecule layer is RECOVERED from '
                   'geometry -- covalent-radius bond perception (1.25x Cordero radii) plus a 3-round '
                   'Weisfeiler-Lehman canonical invariant -- giving 362,007 species; only the '
                   'LOWEST-wb97x_dz.energy frame of each species carries triples, so 4,593,998 frames are '
                   'dropped. Every other frame contributes only to two true aggregates (conformer count, '
                   'conformer energy spread). Energies/dipoles/forces at wB97x/6-31G(d), wB97x/def2-TZVPP '
                   'and CCSD(T)/CBS are REIFIED measurement events (same property, different level of '
                   'theory). 60,000 species emitted by deterministic uniform subsample (seed 20260718).'),
        "primary_doi": '10.6084/m9.figshare.10047041.v1',
        "upstream_dataset_ids": ['ani-1x', 'gdb-11', 'chembl'],
        "generation_process": 'HT-DFT / active-learning conformer sampling + CCSD(T)',
        "extraction_pipeline": 'own parser (harvest_ani1x.py)',
        "retrieved_at": '2026-07-18',
    },
    "orbnet_denali": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'csv+xyz',
        "license": 'CC-BY-4.0',
        "domains": ['quantum-chemistry', 'conformers', 'drug-like-molecules'],
        "source": ('OrbNet Denali Training Data (Christensen et al., J. Chem. Phys. 155, 204103 (2021); '
                   'arXiv:2107.00299); figshare 14883867, denali_labels.tar.gz + denali_xyz_files.tar.gz. '
                   "License read from the figshare REST API: license.name == 'CC BY 4.0'. CONFORMER "
                   'AGGREGATION: 2,344,594 off-equilibrium conformers over 212,905 mol_ids; only the '
                   'LOWEST-dft_energy frame of each mol_id carries triples, so 2,131,689 frames are dropped.'
                   ' The remaining frames feed three genuine molecule-level aggregates: conformer count, DFT'
                   ' conformer energy spread, and the RMSD between GFN1-xTB and wB97X-D3/def2-TZVP RELATIVE '
                   'conformer energies. Energy at the two levels of theory is REIFIED. 133,708 of the '
                   '212,905 mol_ids encode a ChEMBL parent, emitted as derived_from_compound. 80,000 '
                   'molecules by deterministic uniform subsample (seed 20260718).'),
        "primary_doi": '10.6084/m9.figshare.14883867.v2',
        "upstream_dataset_ids": ['chembl', 'jsch', 'ssi', 'qm7b'],
        "generation_process": 'HT-DFT (wB97X-D3/def2-TZVP) + GFN1-xTB',
        "extraction_pipeline": 'own parser (harvest_orbnet_denali.py)',
        "retrieved_at": '2026-07-18',
    },
    "henry_sander": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'sql',
        "license": 'CC-BY-4.0',
        "domains": ['physical-chemistry', 'solubility', 'atmospheric-chemistry'],
        "source": ("Sander, 'Compilation of Henry's law constants (version 5.0.0) for water as solvent', "
                   'Atmos. Chem. Phys. 23, 10901-12440 (2023); '
                   'https://www.henrys-law.org/henry_data/henry_5.0.0_sql.zip. License read from the ACP '
                   "article record: '(c) Author(s) 2023. This work is distributed under the Creative Commons"
                   " Attribution 4.0 License.' 46,434 constants for 10,173 species from 995 references; "
                   'parsed counts match the source exactly. Each value is a REIFIED measurement event '
                   "carrying its determination-method code, its van 't Hoff temperature dependence and its "
                   "literature reference (with the reference's own DOI), because the database deliberately "
                   'keeps many disagreeing literature values per species. H(s,cp) spans ~20 decades and is '
                   'binned BY DECADE. 1,305 rows carry no usable value (1,201 empty, 104 non-numeric bounds '
                   "such as 'infinity' or '> 4.9e-4') and are dropped. REACHED VIA the PSDI Physical "
                   'Chemistry Properties collection but harvested from the primary source: PSDI itself was '
                   "rejected (its shipped per-dataset READMEs say 'License: To be confirmed (TBC)' against a"
                   ' CC-BY-4.0 claim at the repo root, no license file on its GitHub repo, and its largest '
                   'MP/BP input (AAT Bioquest) forbids redistribution). No subsampling.'),
        "primary_doi": '10.5194/acp-23-10901-2023',
        "upstream_dataset_ids": ['henry-law-compilation-v5.0.0'],
        "generation_process": 'curated literature compilation (experimental + QSAR)',
        "extraction_pipeline": 'own parser (harvest_henry_sander.py)',
        "retrieved_at": '2026-07-18',
    },
    "fdc": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['food-composition', 'nutrition'],
        "source": ('USDA FoodData Central (SR Legacy 2018-04 + Foundation Foods), CC0 public domain; 8262 '
                   'foods x 240 nutrients; 979939 triples/9424 ent/4 rel; quartile-binned amounts; retrieved'
                   ' 2026-07-22.'),
    },
    "nubase": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'parquet',
        "license": 'CC-BY-3.0',
        "redistribute": True,
        "domains": ['nuclear-physics'],
        "source": ('AME2020 masses + NUBASE2020 (IAEA AMDC, CC-BY-3.0, DOI 10.1088/1674-1137/abddaf); ~3558 '
                   'nuclides; 28678 triples/3787 ent/7 rel; decay chains + elem:<sym> bridge; retrieved '
                   '2026-07-22.'),
    },
    "squadds": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'parquet',
        "license": 'MIT',
        "redistribute": True,
        "domains": ['superconducting-qubit', 'device-design', 'simulation'],
        "source": ('SQuADDS superconducting-qubit design/sim DB (HF SQuADDS/SQuADDS_DB, MIT, '
                   'arXiv:2312.13483); 4938 designs; 27434 triples/4993 ent/7 rel; qubit params via transmon'
                   ' Hamiltonian, quartile-binned; retrieved 2026-07-22.'),
    },
    "calisol": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['electrolyte', 'battery', 'ionic-conductivity'],
        "source": ('CALiSol-23 Li-salt/solvent conductivity (DTU Data 10.11583/DTU.c.6929599.v1, CC-BY-4.0);'
                   ' 13825 measurements; 82231 triples/13888 ent/5 rel; retrieved 2026-07-22.'),
    },
    "cellosaurus": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'txt',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['cell-biology', 'cell-line-identity', 'disease-model'],
        "source": ('Cellosaurus v56.0 (SIB/CALIPHO), CC-BY-4.0; 168970 cell lines; 777776 triples/174748 '
                   'ent/7 rel; from_organism->taxon:<ncbi> bridge; derived_from + misidentified_as lineage; '
                   'retrieved 2026-07-22.'),
    },
    "ncbitaxon": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'US-Gov-PD',
        "redistribute": True,
        "domains": ['taxonomy', 'biology', 'classification'],
        "source": ('NCBI Taxonomy (US-Gov public domain); taxon:<ncbi> bridges '
                   'cellosaurus/globi/wikipathways; 1999997 triples/1337764 ent/3 rel (backbone kept, '
                   'species 10% blake2b subsample); doi=10.1093/nar/gkr1178; retrieved 2026-07-22.'),
    },
    "wikipathways": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'gmt',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['pathway', 'gene-sets', 'systems-biology'],
        "source": ('WikiPathways community pathways (release 20260710, H.sapiens), CC0; 81471 triples/10016 '
                   'ent/3 rel; gene:<entrez> bridges CTD; orthogonal to reactome (0 triple overlap); '
                   'doi=10.1093/nar/gkad960; retrieved 2026-07-22.'),
    },
    "noaa_volcano": {
        "layer": 'near',
        "role": 'source-only',
        "fmt": 'json-api',
        "license": 'US-Gov-PD',
        "redistribute": True,
        "domains": ['volcanology', 'natural-hazards', 'geophysics'],
        "source": ('NOAA/NCEI Significant Volcanic Eruptions (US-Gov PD, DOI 10.7289/V5JW8BSH); 900 '
                   'eruptions/278 volcanoes; 6202 triples/1286 ent/8 rel; VEI/deaths/hazard/era; orthogonal '
                   'to georoc; retrieved 2026-07-22.'),
    },
    "mesh": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'nt',
        "license": 'US-Gov-PD',
        "redistribute": True,
        "domains": ['medical-ontology', 'pharmacology', 'anatomy', 'disease'],
        "source": ('MeSH RDF 2023 (NLM/NIH, US-Gov-PD); 1903794 triples/1766635 ent/9 rel; descriptor '
                   'hierarchy + tree numbers + concept/term + pharm-action; retrieved 2026-07-22.'),
    },
    "wri_powerplant": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['energy-infrastructure', 'power-generation'],
        "source": ('WRI Global Power Plant DB v1.3.0 (CC-BY-4.0); 34936 plants/167 countries; 124567 '
                   'triples/35127 ent/4 rel; fuel/country/capacity-bin/era; retrieved 2026-07-22.'),
    },
    "fatigue_cma": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['fatigue', 'metallic-glass', 'high-entropy-alloy'],
        "source": ('FatigueData-CMA2022 (Zhang & Xu, Sci Data 2022, figshare 10.6084/m9.figshare.23007362, '
                   'CC-BY-4.0); 272 datasets/115 papers; 12930 triples/2091 ent/11 rel; S-N/e-N '
                   'specimen-level, da/dN metadata-only; retrieved 2026-07-22.'),
    },
    "nrel_atb": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['energy', 'techno-economic'],
        "source": ('NREL ATB Electricity 2023 (OEDI, CC-BY-4.0, DOI 10.25984/2377191); 20 techs x 3 '
                   'scenarios; 91164 triples/305 ent/7 rel (CAPEX/LCOE/OM quartile bins); NOTE 93pct h,r,t '
                   'dup differ by provenance(scenario,year)-review; retrieved 2026-07-22.'),
    },
    "otol": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['taxonomy', 'phylogenetics', 'species-classification'],
        "source": ('Open Tree of Life OTT v3.7.3 (CC0, properties.json legal=cc0); 1999861 triples/1125680 '
                   'ent/3 rel (backbone+8pct species, subspecies excluded); has_ncbi_id->taxon:<ncbi> '
                   'bridge; doi=10.1073/pnas.1423041112; retrieved 2026-07-22.'),
    },
    "go": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'obo+gaf',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['gene-ontology', 'gene-annotation', 'systems-biology'],
        "source": ('Gene Ontology (go-basic.obo 2026-06-15) + GOA human, CC-BY-4.0; 439844 triples/77130 '
                   'ent/4 rel; is_a/part_of + 337503 annotations; gene:<uniprot> family; go:GO:* bridges '
                   'reactome; doi=10.1093/nar/gkaf273; retrieved 2026-07-22.'),
    },
    "biomodels": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'sbml',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['systems-biology', 'kinetics'],
        "source": ('EBI BioModels curated quantitative SBML models (CC0, verified dc:license; DOI '
                   '10.1093/nar/gkaa1099); 169052 triples/90952 ent/6 rel; '
                   'contains_species/has_reactant/has_product/parameterizes/in_model/described_by; '
                   'quantitative kinetics orthogonal to reactome/rhea; retrieved 2026-07-22.'),
    },
    "chandra_csc": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'US-Gov-PD',
        "redistribute": True,
        "domains": ['x-ray-astronomy', 'astrophysics'],
        "source": ('Chandra Source Catalog v2.1 (NASA/CXC, US-Gov public domain 17 USC 105); 1469027 '
                   'triples/378591 ent; master-source flux + hardness-ratio quartile bins; orthogonal to '
                   'exoplanet/gwosc; NOTE property-bins only (review structural edges); retrieved '
                   '2026-07-22.'),
    },
    "pglib_opf": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'matpower-m',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['electric-grid', 'power-systems', 'topology'],
        "source": ('PGLib-OPF v23.07 (github power-grid-lib, CC-BY-4.0 data, DOI 10.5281/zenodo.3237810); 66'
                   ' MATPOWER base cases; 2000000 triples/1211998 ent/6 rel (bus/branch/gen/load topology + '
                   'Pmax/baseKV bins); retrieved 2026-07-22.'),
    },
    "khazana": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'tsv',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['polymer', 'dielectric', 'dft'],
        "source": ('Khazana polymer dataset (Huan et al., Sci Data 2016; data Dryad DOI 10.5061/dryad.5ht3n,'
                   " CC0-1.0; fetched from authors' gatech mirror as Dryad was PoW-walled); 1073 DFT "
                   'polymers; 5365 triples/1549 ent/4 rel; GGA+HSE06 gap/dielectric/atomization quartile '
                   'bins; orthogonal to nanomine; retrieved 2026-07-22.'),
    },
    "usgs_comcat": {
        "layer": 'near',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'US-Gov-PD',
        "redistribute": True,
        "domains": ['seismology', 'natural-hazards', 'geophysics'],
        "source": ('USGS ANSS ComCat M>=5 since 1900 via FDSN decade CSV (US-Gov PD, DOI 10.5066/F7MS3QZH); '
                   '106897 quakes; 534096 triples/107531 ent/5 rel; magnitude/depth quartile bins, region, '
                   'decade, magtype; retrieved 2026-07-22.'),
    },
    "noaa_storm": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'US-Gov-PD',
        "redistribute": True,
        "domains": ['atmospheric-hazards', 'severe-weather', 'climatology'],
        "source": ('NOAA/NCEI Storm Events (US-Gov PD); decade 2014-2023, 314571 events (stride k=2); '
                   '1421542 triples/314716 ent/5 rel; type/state/month + magnitude/deaths bins; retrieved '
                   '2026-07-22.'),
    },
    "pfam": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'tsv',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['protein-families', 'protein-domains', 'sequence-annotation'],
        "source": ('Pfam-A + InterPro (EMBL-EBI, CC0-1.0 verified relnotes); 116378 triples/76924 ent/4 rel;'
                   ' in_clan/has_go_annotation/is_a_parent/has_type; go:GO:* bridges the go KG; '
                   'doi=10.1093/nar/gkae1082; retrieved 2026-07-22.'),
    },
    "faostat": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['agriculture', 'food-systems', 'crop-production'],
        "source": ('FAOSTAT Production Crops/Livestock QCL (CC-BY-4.0; +FAO ToU no-commercial-promotion); '
                   'crop production+yield 2000-2024 ISO3; 266084 reified records; 1341136 triples/266487 '
                   'ent/6 rel quartile bins; retrieved 2026-07-22.'),
    },
    "noaa_spaceweather": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'txt-html',
        "license": 'US-Gov-PD',
        "redistribute": True,
        "domains": ['heliophysics', 'space-weather', 'solar-physics'],
        "source": ('NOAA NCEI/SWPC space-weather (US-Gov PD): GOES XRS flares 1975-2017 + Kp/ap 1932-2018 + '
                   'SWPC SEP 1976-2026; 326669 triples/87135 ent/10 rel; 77477 flares+3412 storms+319 SEP; '
                   'GOES class/AR/quartile bins; orthogonal to gwosc/chandra_csc; retrieved 2026-07-22.'),
    },
    "fars": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'tsv',
        "license": 'US-Gov-PD',
        "redistribute": True,
        "domains": ['transport-safety-epidemiology'],
        "source": ('NHTSA FARS (US-Gov PD 17 USC 105); years 2018-2022 (2M cap); 182548 crashes/281028 '
                   'vehicles/447280 persons; 1725963 triples/910927 ent/6 rel; crash-vehicle-person + '
                   'weather/light/state/impairment; retrieved 2026-07-22.'),
    },
    "pbdb": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['paleobiology', 'fossil-occurrence', 'biostratigraphy'],
        "source": ('Paleobiology Database direct API base_name=Chordata (CC-BY-4.0, NOT VertNet NC mirror; '
                   'DOI 10.1017/pab.2015.39); 313254 fossil occurrences; 963712 triples/429440 ent/5 rel; '
                   'occ->taxon/collection/formation, collection->interval/country; orthogonal to macrostrat;'
                   ' retrieved 2026-07-22.'),
    },
    "asap7": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'liberty',
        "license": 'BSD-3-Clause',
        "redistribute": True,
        "domains": ['pdk', 'semiconductor-device', 'standard-cell-library'],
        "source": ('ASAP7 7nm PREDICTIVE academic FinFET PDK (github The-OpenROAD-Project/asap7, '
                   'BSD-3-Clause, doi:10.1016/j.mejo.2016.04.006; NOT real-fab, orthogonal to '
                   'sky130/gf180mcu/ihp_sg13g2); 1770 cells; 26835 triples/10175 ent/9 rel; '
                   'cell/library/function/pin + area/delay quartile bins; retrieved 2026-07-22.'),
    },
    "uspto_rxn": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'smiles',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['organic-reactions', 'synthesis', 'cheminformatics'],
        "source": ('USPTO patent reactions (Lowe, figshare 10.6084/m9.figshare.5104873, CC0); text-mined '
                   'US-patent reaction SMILES 1976-2016; 1938987 triples/774545 ent/4 rel; reaction '
                   'has_reactant/reagent/product mol:<rdkit-canonical>, reported_in patent; keyed-hash '
                   'subsample 0.235; organic-synthesis (distinct from reactome/rhea); retrieved 2026-07-22.'),
    },
    "pubchemqc": {
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['quantum-chemistry', 'electronic-structure', 'molecules'],
        "source": ('PubChemQC B3LYP/6-31G*//PM6 (Nakata et al., arXiv:2305.18454 2023; method paper '
                   '10.1021/acs.jcim.7b00083) via HF molssiai-hub/pubchemqc-b3lyp, CC-BY-4.0; full set '
                   '~85.9M molecules, streamed FIRST shard only (200000 S0 ground-state molecules, ~4GB, not'
                   ' committed); 1612683 triples/268347 ent/5 rel; mol:<obabel-canonical-smiles> '
                   'has_formula/contains_element + HOMO/LUMO/gap quartile bins (eV) at B3LYP/6-31G*; NO '
                   'TDDFT/excited-state fields in this release (ground-state only); mol:/elem:/formula: '
                   'bridge to qm9/spice/uspto_rxn; retrieved 2026-07-22.'),
    },
    "gwas": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'tsv',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['population-genomics', 'variant-trait-association', 'gwas'],
        "source": ('NHGRI-EBI GWAS Catalog full associations v1.0.3.1 (EBI ToU '
                   'freely-available/public-domain-equiv, doi 10.1093/nar/gkac1010); 1990242 triples/679447 '
                   'ent/5 rel; associated_with/mapped_to_gene + reified p-value quartiles; '
                   'snp:/trait:efo/gene: family; 0 NC rows (NC summary-stats in separate repo); retrieved '
                   '2026-07-22.'),
    },
    "faers": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['pharmacovigilance', 'drug-safety', 'adverse-event-reporting'],
        "source": ('openFDA FAERS drug adverse-event spontaneous reports (CC0 public-domain, '
                   'https://open.fda.gov/license/; api.fda.gov/download.json export 2026-07-22); recent '
                   'slice 2026q1 partitions 1-8/34 = 96000 reports (2M cap); 1204973 triples/108195 ent/3 '
                   'rel; report lists_drug (openFDA generic name) / has_reaction (MedDRA PT) + drug '
                   'co_reported_with_reaction aggregate (support>=2); spontaneous-report co-occurrence, '
                   'distinct from curated chembl/ctd; retrieved 2026-07-22.'),
    },
    "string": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'tsv',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['protein-protein-interaction', 'systems-biology', 'proteomics'],
        "source": ('STRING v12.0 PPI (5 model organisms 9606/10090/4932/511145/3702, combined_score>=700), '
                   'CC-BY-4.0; 1875702 triples/968964 ent/3 rel; protein interacts_with + reified confidence'
                   ' quartiles + taxon:<ncbi> bridge; doi=10.1093/nar/gkac1000; retrieved 2026-07-22.'),
    },
    "fda510k": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['medical-device-regulatory-science', 'premarket-notification'],
        "source": ('openFDA device 510(k) clearances (CC0/public-domain, meta.license=open.fda.gov/license, '
                   'export 2026-07-22); 175559 submissions; 858869 triples/375030 ent/5 rel; '
                   'submission->device/applicant/decision/committee + product_code; GMDN omitted; retrieved '
                   '2026-07-22.'),
    },
    "grin": {
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'US-Gov-PD',
        "redistribute": True,
        "domains": ['germplasm', 'genebank', 'agriculture', 'plant-genetic-resources'],
        "source": ('USDA NPGS/GRIN-Global crop germplasm via GBIF DwC-A 85802736 (US-Gov PD 17 USC 105; GBIF'
                   ' mediation CC-BY-4.0); 311306 accessions; 898673 triples/324901 ent/3 rel; '
                   'has_taxon/held_at/originated_in_country; retrieved 2026-07-22.'),
    },
    "bindingdb": {
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'CC-BY-SA-3.0',
        "redistribute": True,
        "share_alike": True,
        "separate_layer": True,
        "domains": ['protein-ligand-binding', 'bioactivity', 'medicinal-chemistry'],
        "source": ('BindingDB_All 2026-07 (SHARE-ALIKE CC-BY-SA-3.0, contains ChEMBL-imported; DOI '
                   '10.1093/nar/gkv1072); 3.2M affinity rows -> 1998942 triples/746333 ent/5 rel '
                   '(deterministic subsample); mol:<smiles> binds_target target:<uniprot>, reified affinity '
                   'quartile bins (ki/kd/ic50); target:<uniprot> bridges pdb/go; VIRAL separate layer; '
                   'retrieved 2026-07-22.'),
    },
    "geotraces": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['marine-geochemistry', 'trace-element-isotopes', 'oceanography'],
        "source": ('GEOTRACES IDP2021v2 Seawater Discrete Sample (BODC PDL '
                   'doi:10.5285/ff46f034-f47c-05f9-e053-6c86abc0dc7e, CC-BY-4.0, anonymous open access); '
                   '258351 TEI measurements/56 elements/3218 stations; 1039760 triples/263088 ent/6 rel; '
                   'concentration+depth quartile bins; elem:<symbol> bridges periodic table; orthogonal to '
                   'georoc; retrieved 2026-07-23.'),
    },
    "pdb": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'parquet',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['structural-biology', 'macromolecule'],
        "source": ('RCSB Protein Data Bank structure-level metadata (data.rcsb.org GraphQL, CC0); 257170 '
                   'structures; 1511874 triples/317758 ent/5 rel; '
                   'has_experimental_method/from_organism/contains_ligand/has_resolution_bin/classified_as; '
                   'taxon:<ncbi> bridges bio KGs; doi=10.1093/nar/28.1.235; retrieved 2026-07-22.'),
    },
    "ensdf": {
        "layer": 'near',
        "role": 'source',
        "fmt": 'csv',
        "license": 'IAEA-ToU-attribution',
        "redistribute": True,
        "domains": ['nuclear-structure', 'level-schemes', 'gamma-spectroscopy'],
        "source": ('ENSDF adopted levels+gammas (NSDD/NNDC, DOI 10.18139/nndc.ensdf/1845010), harvested via '
                   'IAEA NDS LiveChart API nds.iaea.org/relnsd/v1/data. NNDC/BNL states no license '
                   "(DOE-contractor lab, no US-Gov-PD presumption); IAEA ToU verbatim: 'encourages the use, "
                   'reproduction and dissemination of the text, multimedia and data presented ... for use in'
                   ' commercial and non-commercial products or services, provided that appropriate '
                   "acknowledgement of the IAEA as the source is given' -> attribution-only, "
                   'CC-BY-equivalent. 3384 nuclides / 193099 adopted levels (complete); gammas for 733 '
                   'nuclides (105048 edges, partial cache, resumable); 626357 triples/198456 ent/5 rel; '
                   'level-energy quartile bins; nuclide:/elem:/class:jp_* ids bridge nubase '
                   '(nubase=ground-state masses+decay, ensdf=excited-level schemes); retrieved 2026-07-22.'),
    },
    "ord": {
        "share_alike": True,
        "separate_layer": True,
        "layer": 'bridge',
        "role": 'source',
        "fmt": 'protobuf',
        "license": 'CC-BY-SA-4.0',
        "redistribute": True,
        "domains": ['organic-reactions', 'synthesis', 'reaction-conditions', 'cheminformatics'],
        "source": ('Open Reaction Database (github open-reaction-database/ord-data, CC-BY-SA-4.0 '
                   'SHARE-ALIKE->separate layer; DOI 10.1021/jacs.1c09820); 2.43M experimental reactions -> '
                   '1793961 triples/724246 ent/6 rel (keyed-hash subsample 0.125); reaction '
                   'has_reactant/catalyst/solvent/product mol:<rdkit> + yield/temp quartile bins; '
                   'experimental conditions richer than uspto_rxn; retrieved 2026-07-22.'),
    },
    "sider": {
        "share_alike": True,
        "separate_layer": True,
        "layer": 'far',
        "role": 'source',
        "fmt": 'tsv',
        "license": 'CC-BY-SA-4.0',
        "redistribute": True,
        "domains": ['pharmacovigilance', 'drug-safety', 'adverse-drug-reaction'],
        "source": ('SIDER 4.1 drug side-effect resource (label-mined ADRs, MedDRA+STITCH; '
                   'http://sideeffects.embl.de/download/; side-effect files SHARE-ALIKE CC-BY-SA-4.0 '
                   'verified live 2026-07-22 rel=license by-sa/4.0 no-NC, drug_names CC0; DOI '
                   '10.1093/nar/gkv1075); 1430 drugs; 315919 triples/64013 ent/4 rel; drug has_side_effect '
                   'adr:<meddra_pt> (140677 curated pairs ~ published 140064) + reified SideEffectEvent '
                   'for_drug/for_side_effect/has_frequency_bin (on-drug non-placebo frequency quartile '
                   'bins); label-derived curation, distinct from faers spontaneous-report co-occurrence; '
                   'VIRAL separate layer; retrieved 2026-07-22.'),
    },
    "gtopdb": {
        "share_alike": True,
        "separate_layer": True,
        "layer": 'bridge',
        "role": 'source-only',
        "fmt": 'csv',
        "license": 'CC-BY-SA-4.0',
        "redistribute": True,
        "domains": ['pharmacology', 'ligand-target-interaction', 'medicinal-chemistry', 'bioactivity'],
        "source": ('IUPHAR/BPS Guide to PHARMACOLOGY (GtoPdb) v2026.2 published 2026-06-15 '
                   '(guidetopharmacology.org/DATA/{interactions,ligands,targets_and_families}.csv); content '
                   'CC-BY-SA-4.0 + database ODbL, BOTH share-alike/viral verified live 2026-07-22 -> '
                   'SEPARATE LAYER; 24599 interactions/13856 ligands/3383 targets; 108837 triples/33603 '
                   'ent/7 rel; ligand:<gtp_id> targets_protein target:<uniprot> + reified Interaction '
                   'of_ligand/on_target/has_affinity_bin (pooled median pAffinity QUARTILE bins over '
                   'pKi/pIC50/pEC50/pKd)/of_affinity_type, ligand has_type class:ligandtype/*, target '
                   'in_family class:family/*; target:<uniprot> (human SwissProt) bridges '
                   'pdb/bindingdb/string/go; expert-curated pharmacology (distinct from chembl/bindingdb '
                   'bulk bioactivity); DOI 10.1093/nar/gkad944; retrieved 2026-07-22.'),
    },
    "drugcentral": {
        "share_alike": True,
        "separate_layer": True,
        "layer": 'far',
        "role": 'source-only',
        "fmt": 'tsv',
        "license": 'CC-BY-SA-4.0',
        "redistribute": True,
        "domains": ['approved-drugs', 'drug-target', 'drug-indication', 'mechanism-of-action', 'pharmacology'],
        "source": ('DrugCentral online drug compendium (drugcentral.org/download); CC-BY-SA-4.0 '
                   "SHARE-ALIKE/viral verified live 2026-07-22 at drugcentral.org/privacy ('DrugCentral is "
                   'available under Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA '
                   "4.0)') -> SEPARATE LAYER; built from drug.target.interaction.tsv.gz (2021_09_01) + "
                   'omop_relationship & structures tables stream-extracted from '
                   'drugcentral.dump.11012023.sql.gz (1.4GB pg dump, NOT committed); 4995 drugs; 36138 '
                   'triples/9059 ent/3 rel; drug:<name-slug> has_target target:<uniprot> (21960), '
                   'has_moa_action action:<action-type> (2188, ACTION_TYPE agonist/inhibitor/...), '
                   'has_indication disease:<umls_cui|snomed> (11990); purely categorical, no binning; '
                   'target:<uniprot> bridges pdb/bindingdb/string/gtopdb/go; DOI 10.1093/nar/gkw993; '
                   'retrieved 2026-07-22.'),
    },
    "atnf_psr": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'psrcat-db',
        "license": 'GPL-3.0-or-later',
        "redistribute": True,
        "share_alike": True,
        "separate_layer": True,
        "license_needs_human_review": True,
        "domains": ['pulsars', 'neutron-stars', 'radio-astronomy', 'stellar-catalog'],
        "source": ('ATNF Pulsar Catalogue (PSRCAT) v2.8.1 psrcat.db, atnf.csiro.au/research/pulsar/psrcat '
                   '(DOI 10.1086/428488, Manchester+ 2005); 4393 pulsars; 15185 triples/4489 ent/5 rel; '
                   'has_spin_period_bin/has_dm_bin (quartiles over catalogue distribution; P0 else 1/F0) + '
                   'classified_as (binary from BINARY param, millisecond P<30ms, magnetar/HE/RRAT/NRAD/XINS '
                   "from TYPE, '(?)' uncertain codes skipped) + member_of globular cluster (GC: assoc, "
                   'alias-canonicalized M15=NGC7078 etc.) + discovered_in survey (first SURVEY code = '
                   "discovery survey, names from psrcat_help section 4). LICENSE: download.html 'Copyright "
                   "and Referencing' states verbatim 'PSRCAT is free software: you can redistribute it "
                   'and/or modify it under the terms of the GNU General Public License ... either version 3 '
                   "... or (at your option) any later version' and the package README defines PSRCAT as 'the"
                   " source code of psrcat and the public database (psrcat.db)' -- explicit redistribution "
                   'grant, but COPYLEFT (GPL not on data_pipeline/README.md section 6 permitted list; '
                   'treated like ShareAlike -> separate layer) and the same page also invokes the CSIRO '
                   'Legal Notice and Disclaimer, so HELD for human license review before corpus release. '
                   'HEASARC atnfpulsar mirror checked and rejected as basis (weekly re-publication of this '
                   'same table, acknowledgement request only, no independent grant). retrieved 2026-07-22.'),
    },
    "neon_plant": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'csv',
        "license": 'CC-BY-4.0',
        "redistribute": True,
        "domains": ['terrestrial-ecology', 'plant-diversity', 'vegetation-cover'],
        "source": ('NSF NEON Plant presence and percent cover DP1.10058.001 (CC-BY-4.0 verified live '
                   'neonscience.org/usage-policies 2026-07-22; product DOI 10.48443/zp67-s364). Native '
                   'div_1m2Data-basic percentCover records; live NEON API login-walled (403 since '
                   '2026-06-30) so built from MIT-licensed genophenoenvo/neon-datasets archive of same '
                   'DP1.10058.001 uids (293078 obs, 2013-2019, 39 sites); 1172805 triples/297470 ent/4 rel; '
                   'obs observed_taxon/at_site/in_bout_year + percentCover quartile has_cover_bin, plot '
                   'at_site; retrieved 2026-07-22.'),
    },
    "disbiome": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'json',
        "license": 'CC0-1.0',
        "redistribute": True,
        "domains": ['host-microbiome-disease', 'microbiome', 'disease-association'],
        "source": ('Disbiome database (curated microbiota-disease associations from published literature; '
                   'disbiome.ugent.be, DOI 10.1186/s12866-018-1197-5). Content CC0-1.0: the BMC Microbiology'
                   " 18:50 (2018) paper states verbatim 'The Creative Commons Public Domain Dedication "
                   "waiver ... applies to the data made available in this article' (article text CC-BY-4.0)."
                   ' Origin API disbiome.ugent.be:8080 firewalled from harvest env (TCP timeout :80/:8080, '
                   'refused :443) -> harvested SAME records from live NCATS mirror '
                   'pending.biothings.io/disbiome (build 20240710, 10866 experiments, parser '
                   'github.com/lucyzhang95/Disbiome_data), which additionally grounds organisms to NCBI '
                   'taxids + diseases to MedDRA/EFO/MONDO/HP/Orphanet; 69143 triples/12232 ent/10 rel; '
                   'microbe increased_in/decreased_in disease + reified assoc evidenced_by pub:<pmid>, '
                   'observed_in_sample/detected_by_method/observed_in_host, has_taxon_rank/has_microbe_kind;'
                   ' all categorical (no binning); taxon:<ncbi> bridges globi/ncbitaxon/otol/string; NEW '
                   'AXIS host-microbiome-disease (globi is species/food-web, not host-microbiome); doi on '
                   'evidenced_by rows only, no year fabricated; retrieved 2026-07-22.'),
    },
    "epa_tri": {
        "layer": 'far',
        "role": 'source',
        "fmt": 'csv',
        "license": 'US-Gov-PD',
        "redistribute": True,
        "domains": ['environmental-emissions', 'chemical-release-reporting', 'industrial-ecology'],
        "source": ('EPA Toxics Release Inventory Basic Data Files (US-Gov PD 17 USC 105); years 2018-2024 '
                   '(2M cap); 555465 forms/27392 facilities/634 chemicals; 1840781 triples/584039 ent/6 rel;'
                   ' facility->chem/NAICS/state + reified release events with quartile lb bins; orthogonal '
                   'to epa_dsstox/toxcast/ecotox; retrieved 2026-07-22.'),
    },
}

# Graphs whose license text needs a human read before any redistribution of derived data.
LICENSE_HOLD = [k for k, m in REGISTRY.items() if m.get("license_needs_human_review")]

NEAR = [k for k, m in REGISTRY.items() if m["layer"] == "near"]
BRIDGE = [k for k, m in REGISTRY.items() if m["layer"] == "bridge"]
FAR = [k for k, m in REGISTRY.items() if m["layer"] == "far"]
PUBLIC_SOURCES = NEAR + BRIDGE + FAR
