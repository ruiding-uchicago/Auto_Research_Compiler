# Data sources of the SciKGFM pretraining panel

SciKGFM pretrains on 150 scientific knowledge graphs (121,674,080 triples; Appendix A.21.1,
Table A38). This repository distributes no graph data. It ships the scripts that download each
public source and convert it into the unified triple schema (`data_pipeline/README.md`).
**149 of the 150 graphs are buildable from public sources with these scripts.** The 150th,
`fetkg` (the field-effect sensor device graph of the `target` layer, 46,454 triples, held out by
fold F), is not public and has no build script here.

How to read this table:

- **License** is the license recorded when the graph was harvested (`data_pipeline/registry.py`).
  Licenses of upstream data are set by their owners and can change; the upstream page is
  authoritative.
- **check terms before use** marks sources whose terms were unclear, mixed per record, or absent
  at harvest time. Read the upstream terms before using or redistributing data derived from them.
- **ShareAlike** marks CC-BY-SA (and GPL) sources: derived data carries the same license.
- US-Gov-PD and public-domain-usgs mark US federal works (17 U.S.C. 105).
- Several graphs are deterministic subsamples of a larger upstream release; the build script states
  the sampling rule and seed.

| # | Graph | Layer | Triples | Source | License | Build script | Notes |
|---|---|---|---:|---|---|---|---|
| 1 | `pubchem` | bridge | 10,360,892 | <https://ftp.ncbi.nlm.nih.gov/pubchem/RDF/> | public-domain | `data_pipeline/parsers/pubchem.py` |  |
| 2 | `primekg` | far | 8,100,128 | <https://doi.org/10.7910/DVN/IXA7BM> | Harvard Dataverse terms | `data_pipeline/parsers/primekg.py` | check terms before use |
| 3 | `mekg` | near | 6,874,587 | <https://doi.org/10.22002/h88fq-dk449> | CaltechDATA record terms | `data_pipeline/parsers/mekg.py` + `harvest_mekg.py` | check terms before use |
| 4 | `matkg` | near | 5,396,084 | <https://zenodo.org/records/10144972> | CC-BY-4.0 | `data_pipeline/parsers/matkg.py` |  |
| 5 | `hetionet` | far | 2,250,197 | <https://github.com/hetio/hetionet> | CC0 | `data_pipeline/parsers/hetionet.py` |  |
| 6 | `pglib_opf` | near | 2,000,000 | <https://doi.org/10.5281/zenodo.3237810> | CC-BY-4.0 | `data_pipeline/harvest_pglib_opf.py` |  |
| 7 | `ncbitaxon` | far | 1,999,997 | <https://ftp.ncbi.nlm.nih.gov/pub/taxonomy/taxdump.tar.gz> | US-Gov-PD | `data_pipeline/harvest_ncbitaxon.py` |  |
| 8 | `otol` | far | 1,999,861 | <https://tree.opentreeoflife.org/> | CC0-1.0 | `data_pipeline/harvest_otol.py` |  |
| 9 | `bindingdb` | bridge | 1,998,942 | <https://www.bindingdb.org/> | CC-BY-SA-3.0 (recorded); BindingDB states CC-BY for its own curated records and CC-BY-SA-3.0 for records imported from ChEMBL | `data_pipeline/harvest_bindingdb.py` | ShareAlike |
| 10 | `gwas` | far | 1,990,242 | <https://ftp.ebi.ac.uk/pub/databases/gwas/releases/latest/> | CC0-1.0 | `data_pipeline/harvest_gwas.py` |  |
| 11 | `uspto_rxn` | bridge | 1,938,987 | <https://doi.org/10.6084/m9.figshare.5104873> | CC0-1.0 | `data_pipeline/harvest_uspto_rxn.py` |  |
| 12 | `mesh` | far | 1,903,794 | <https://nlmpubs.nlm.nih.gov/projects/mesh/rdf/mesh.nt.gz> | US-Gov-PD | `data_pipeline/harvest_mesh.py` |  |
| 13 | `lotus` | bridge | 1,900,000 | <https://doi.org/10.5281/zenodo.5794106> | CC-BY-4.0 | `data_pipeline/harvest_lotus.py` |  |
| 14 | `ceder_synth` | near | 1,886,155 | <https://doi.org/10.6084/m9.figshare.9722159.v3> | CC-BY-4.0 | `data_pipeline/harvest_ceder_synth.py` |  |
| 15 | `thermoml` | bridge | 1,884,953 | <https://doi.org/10.18434/mds2-2422> | NIST-Open-License | `data_pipeline/harvest_thermoml.py` |  |
| 16 | `string` | far | 1,875,702 | <https://string-db.org/> | CC-BY-4.0 | `data_pipeline/harvest_string.py` |  |
| 17 | `nmrexp` | bridge | 1,863,961 | <https://doi.org/10.5281/zenodo.17296666> | CC-BY-4.0 | `data_pipeline/harvest_nmrexp.py` |  |
| 18 | `epa_tri` | far | 1,840,781 | <https://www.epa.gov/toxics-release-inventory-tri-program/tri-basic-data-files-calendar-years-1987-present> | US-Gov-PD | `data_pipeline/harvest_epa_tri.py` |  |
| 19 | `coconut` | bridge | 1,829,191 | <https://coconut.naturalproducts.net/download> | CC0 | `data_pipeline/harvest_coconut.py` |  |
| 20 | `orbnet_denali` | bridge | 1,816,828 | <https://doi.org/10.6084/m9.figshare.14883867> | CC-BY-4.0 | `data_pipeline/harvest_orbnet_denali.py` |  |
| 21 | `epa_toxcast` | far | 1,815,482 | <https://doi.org/10.3389/ftox.2023.1275980> | CC0 | `data_pipeline/harvest_epa_toxcast.py` |  |
| 22 | `ord` | bridge | 1,793,961 | <https://open-reaction-database.org> | CC-BY-SA-4.0 | `data_pipeline/harvest_ord.py` | ShareAlike |
| 23 | `macrostrat` | far | 1,793,108 | <https://macrostrat.org/> | CC-BY-4.0 | `data_pipeline/harvest_macrostrat.py` |  |
| 24 | `mdf_g4mp2_solv` | bridge | 1,786,062 | <https://data.materialsdatafacility.org/foundry/foundry_g4mp2_solvation_v1.2/g4mp2_data.json> | CC-BY-4.0 | `data_pipeline/harvest_mdf_g4mp2_solv.py` |  |
| 25 | `fars` | far | 1,725,963 | <https://www.nhtsa.gov/file-downloads?p=nhtsa/downloads/FARS/> | US-Gov-PD | `data_pipeline/harvest_fars.py` |  |
| 26 | `georoc` | bridge | 1,694,337 | <https://doi.org/10.25625/2JETOA> | CC-BY-SA-4.0 | `data_pipeline/harvest_georoc.py` | ShareAlike |
| 27 | `tmqm` | bridge | 1,682,004 | <https://github.com/uiocompcat/tmQM> | MIT | `data_pipeline/harvest_tmqm.py` |  |
| 28 | `chembl` | bridge | 1,661,768 | <https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBL-RDF/> | CC-BY-SA-3.0 | `data_pipeline/parsers/chembl.py` | ShareAlike |
| 29 | `pubchemqc` | bridge | 1,612,683 | <https://nakatamaho.riken.jp/pubchemqc.riken.jp/> | CC-BY-4.0 | `data_pipeline/harvest_pubchemqc.py` |  |
| 30 | `usgs_mrds` | bridge | 1,519,661 | <https://mrdata.usgs.gov/mrds/mrds-csv.zip> | public-domain-usgs | `data_pipeline/harvest_usgs_mrds.py` |  |
| 31 | `pdb` | far | 1,511,874 | <https://www.rcsb.org/> | CC0-1.0 | `data_pipeline/harvest_pdb.py` |  |
| 32 | `usgs_ngdb` | bridge | 1,509,853 | <https://mrdata.usgs.gov/ngdb/rock/ngdbrock-tab.zip> | public-domain-usgs | `data_pipeline/harvest_usgs_ngdb.py` |  |
| 33 | `mc_formed` | bridge | 1,506,736 | <https://doi.org/10.24435/materialscloud:yn-vz> | CC-BY-4.0 | `data_pipeline/harvest_mc_formed.py` |  |
| 34 | `chandra_csc` | far | 1,469,027 | <https://cxc.cfa.harvard.edu/csc/> | US-Gov-PD | `data_pipeline/harvest_chandra_csc.py` |  |
| 35 | `noaa_storm` | far | 1,421,542 | <https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/> | US-Gov-PD | `data_pipeline/harvest_noaa_storm.py` |  |
| 36 | `mona` | bridge | 1,400,903 | <https://mona.fiehnlab.ucdavis.edu/> | CC-BY-4.0 (MoNA default) + CC0 + CC-BY-SA, screened per record | `data_pipeline/harvest_mona.py` | check terms before use |
| 37 | `qm9` | bridge | 1,372,761 | <https://doi.org/10.6084/m9.figshare.c.978904> | CC0-1.0 | `data_pipeline/harvest_qm9.py` |  |
| 38 | `faostat` | far | 1,341,136 | <https://bulks-faostat.fao.org/production/> | CC-BY-4.0 | `data_pipeline/harvest_faostat.py` |  |
| 39 | `perovskite` | near | 1,303,412 | <https://doi.org/10.17172/NOMAD/2024.09.24-1> | CC-BY-4.0 | `data_pipeline/parsers/perovskite.py` + `harvest_perovskite.py` |  |
| 40 | `ani1x` | bridge | 1,292,422 | <https://github.com/aiqm/ANI1x_datasets> | CC0-1.0 | `data_pipeline/harvest_ani1x.py` |  |
| 41 | `oc20` | near | 1,246,457 | <https://dl.fbaipublicfiles.com/opencatalystproject/data/> | CC-BY-4.0 | `data_pipeline/harvest_oc20.py` |  |
| 42 | `faers` | far | 1,204,973 | <https://open.fda.gov/data/downloads/> | CC0-1.0 | `data_pipeline/harvest_faers.py` |  |
| 43 | `openkim` | near | 1,181,532 | <https://query.openkim.org/api> | mixed open, verified per item: BSD-3-Clause 755 / CDDL-1.0 386 / LGPL-2.1 171 / public-domain 122 / GPL-2.0 57 / MIT 12 / GPL-3.0 3 / MPL-2.0 1 / Apache-2.0 1 | `data_pipeline/harvest_openkim.py` | check terms before use |
| 44 | `neon_plant` | far | 1,172,805 | <https://doi.org/10.48443/zp67-s364> | CC-BY-4.0 | `data_pipeline/harvest_neon_plant.py` |  |
| 45 | `qmugs` | bridge | 1,130,950 | <https://doi.org/10.3929/ethz-b-000482129> | CC-BY-SA-3.0 | `data_pipeline/harvest_qmugs.py` | ShareAlike |
| 46 | `exfor` | near | 1,129,177 | <https://nds.iaea.org/nrdc/exfor-master/exfor-2025/exfor-2025.zip> | CC-BY-4.0 | `data_pipeline/harvest_exfor.py` |  |
| 47 | `geotraces` | near | 1,039,760 | <https://doi.org/10.5285/ff46f034-f47c-05f9-e053-6c86abc0dc7e> | CC-BY-4.0 | `data_pipeline/harvest_geotraces.py` |  |
| 48 | `mdf_osdb` | near | 1,023,354 | <https://doi.org/10.18126/c5z9-zej7> | CC-BY-4.0 | `data_pipeline/harvest_mdf_osdb.py` |  |
| 49 | `fdc` | far | 979,939 | <https://fdc.nal.usda.gov/download-datasets/> | CC0-1.0 | `data_pipeline/harvest_fdc.py` |  |
| 50 | `pbdb` | far | 963,712 | <https://paleobiodb.org/> | CC-BY-4.0 | `data_pipeline/harvest_pbdb.py` |  |
| 51 | `grin` | far | 898,673 | <https://npgsweb.ars-grin.gov/gringlobal/> | US-Gov-PD | `data_pipeline/harvest_grin.py` |  |
| 52 | `fda510k` | far | 858,869 | <https://download.open.fda.gov/device/510k/device-510k-0001-of-0001.json.zip> | CC0-1.0 | `data_pipeline/harvest_fda510k.py` |  |
| 53 | `cellosaurus` | far | 777,776 | <https://www.cellosaurus.org/> | CC-BY-4.0 | `data_pipeline/harvest_cellosaurus.py` |  |
| 54 | `globi` | far | 689,945 | <https://depot.globalbioticinteractions.org/snapshot/target/data/tsv> | CC-BY-4.0 (aggregate) + per-upstream-dataset screen | `data_pipeline/harvest_globi.py` | check terms before use |
| 55 | `ensdf` | near | 626,357 | <https://doi.org/10.18139/nndc.ensdf/1845010> | IAEA-ToU-attribution | `data_pipeline/harvest_ensdf.py` | check terms before use |
| 56 | `mofkg` | near | 620,718 | <https://github.com/MontageBai/KGFM> | no license statement found | `data_pipeline/parsers/mofkg.py` + `harvest_mofkg.py` | check terms before use |
| 57 | `qmof` | near | 568,003 | <https://doi.org/10.6084/m9.figshare.13147324> | CC-BY-4.0 | `data_pipeline/harvest_qmof.py` |  |
| 58 | `rhea` | far | 539,806 | <https://www.rhea-db.org> | CC-BY-4.0 | `data_pipeline/harvest_rhea.py` |  |
| 59 | `usgs_comcat` | near | 534,096 | <https://doi.org/10.5066/F7MS3QZH> | US-Gov-PD | `data_pipeline/harvest_usgs_comcat.py` |  |
| 60 | `reactome` | far | 490,932 | <https://reactome.org> | CC0 | `data_pipeline/harvest_reactome.py` |  |
| 61 | `reddb` | bridge | 458,315 | <https://doi.org/10.7910/DVN/F3QFSQ> | CC0-1.0 | `data_pipeline/harvest_reddb.py` |  |
| 62 | `go` | far | 439,844 | <https://geneontology.org/> | CC-BY-4.0 | `data_pipeline/harvest_go.py` |  |
| 63 | `oqmd` | near | 425,371 | <https://oqmd.org> | CC-BY-4.0 | `data_pipeline/harvest_oqmd.py` |  |
| 64 | `brenda` | far | 408,685 | <https://www.brenda-enzymes.org/download.php> | CC-BY-4.0 | `data_pipeline/harvest_brenda.py` |  |
| 65 | `zeosyn` | near | 408,195 | <https://github.com/eltonpan/zeosyn_dataset> | MIT | `data_pipeline/harvest_zeosyn.py` |  |
| 66 | `oc22` | near | 370,078 | <https://dl.fbaipublicfiles.com/opencatalystproject/data/oc22/> | CC-BY-4.0 | `data_pipeline/harvest_oc22.py` |  |
| 67 | `omat24` | near | 356,269 | <https://github.com/facebookresearch/fairchem/blob/main/docs/inorganic_materials/datasets/omat24.md> | CC-BY-4.0 | `data_pipeline/harvest_omat24.py` |  |
| 68 | `mc2d` | near | 351,133 | <https://doi.org/10.24435/materialscloud:36-nd> | CC-BY-4.0 | `data_pipeline/parsers/mc2d.py` + `harvest_mc2d.py` |  |
| 69 | `chebi` | bridge | 346,194 | <https://ftp.ebi.ac.uk/pub/databases/chebi/ontology/> | CC-BY-4.0 | `data_pipeline/parsers/chebi.py` |  |
| 70 | `wqp` | far | 344,842 | <https://www.waterqualitydata.us/> | public-domain-usgs | `data_pipeline/harvest_wqp.py` |  |
| 71 | `deep4chem` | bridge | 335,677 | <https://doi.org/10.6084/m9.figshare.12045567.v3> | CC-BY-4.0 | `data_pipeline/harvest_deep4chem.py` |  |
| 72 | `mc_topoclass` | near | 333,852 | <https://doi.org/10.24435/materialscloud:zk-gc> | CC-BY-4.0 | `data_pipeline/harvest_mc_topoclass.py` |  |
| 73 | `noaa_spaceweather` | far | 326,669 | <https://www.ngdc.noaa.gov/stp/space-weather/solar-data/solar-features/> | US-Gov-PD | `data_pipeline/harvest_noaa_spaceweather.py` |  |
| 74 | `sider` | far | 315,919 | <http://sideeffects.embl.de/download/> | CC-BY-SA-4.0 | `data_pipeline/harvest_sider.py` | ShareAlike |
| 75 | `henry_sander` | near | 292,397 | <https://www.henrys-law.org/henry_data/henry_5.0.0_sql.zip> | CC-BY-4.0 | `data_pipeline/harvest_henry_sander.py` |  |
| 76 | `transition1x` | bridge | 279,929 | <https://doi.org/10.6084/m9.figshare.19614657> | MIT | `data_pipeline/harvest_transition1x.py` |  |
| 77 | `qm7x` | bridge | 271,683 | <https://doi.org/10.5281/zenodo.4288677> | CC-BY-4.0 | `data_pipeline/harvest_qm7x.py` |  |
| 78 | `spice` | bridge | 237,222 | <https://doi.org/10.5281/zenodo.8222043> | CC0-1.0 | `data_pipeline/harvest_spice.py` |  |
| 79 | `respecth` | bridge | 236,174 | <https://osf.io/nbmzv/> | CC-BY-4.0 | `data_pipeline/harvest_respecth.py` |  |
| 80 | `odac23` | near | 215,903 | <https://github.com/facebookresearch/fairchem/blob/main/docs/dac/datasets/odac23.md> | CC-BY-4.0 | `data_pipeline/harvest_odac23.py` |  |
| 81 | `epa_dsstox` | bridge | 206,149 | <https://doi.org/10.6084/m9.figshare.5965738> | CC-BY-4.0 | `data_pipeline/harvest_epa_dsstox.py` |  |
| 82 | `somas` | bridge | 197,307 | <https://doi.org/10.6084/m9.figshare.14552697> | CC-BY-4.0 | `data_pipeline/harvest_somas.py` |  |
| 83 | `cod` | near | 194,995 | <https://www.crystallography.net/cod/> | CC0 | `data_pipeline/harvest_cod.py` |  |
| 84 | `refractiveindex` | near | 180,685 | <https://refractiveindex.info/download/database/rii-database-2026-05-24.zip> | CC0-1.0 | `data_pipeline/harvest_refractiveindex.py` |  |
| 85 | `biomodels` | far | 169,052 | <https://www.ebi.ac.uk/biomodels> | CC0-1.0 | `data_pipeline/harvest_biomodels.py` |  |
| 86 | `phonondb` | near | 165,015 | <https://github.com/atztogo/phonondb> | CC-BY-4.0 | `data_pipeline/harvest_phonondb.py` |  |
| 87 | `exoplanet` | far | 145,130 | <https://github.com/OpenExoplanetCatalogue/open_exoplanet_catalogue> | MIT | `data_pipeline/harvest_exoplanet.py` |  |
| 88 | `sciglass` | near | 143,378 | <https://github.com/epam/SciGlass> | ODbL | `data_pipeline/harvest_sciglass.py` |  |
| 89 | `wri_powerplant` | far | 124,567 | <https://github.com/wri/global-power-plant-database> | CC-BY-4.0 | `data_pipeline/harvest_wri_powerplant.py` |  |
| 90 | `corrdata` | near | 123,647 | <https://doi.org/10.18434/M3TH4R> | NIST-public-domain | `data_pipeline/harvest_corrdata.py` |  |
| 91 | `nmrshiftdb` | bridge | 120,000 | <https://sourceforge.net/projects/nmrshiftdb2/files/data/nmrshiftdb2withsignals.sd> | open-content (nmrshiftdb2) | `data_pipeline/harvest_nmrshiftdb.py` | check terms before use |
| 92 | `pfam` | far | 116,378 | <https://ftp.ebi.ac.uk/pub/databases/Pfam/> | CC0-1.0 | `data_pipeline/harvest_pfam.py` |  |
| 93 | `catalysis_hub` | near | 110,394 | <https://www.catalysis-hub.org/> | public (catalysis-hub.org / SUNCAT) | `data_pipeline/harvest_catalysis_hub.py` | check terms before use |
| 94 | `supercon` | near | 110,339 | <https://doi.org/10.48505/nims.3837> | CC-BY-4.0 | `data_pipeline/harvest_supercon.py` |  |
| 95 | `gtopdb` | bridge | 108,837 | <https://www.guidetopharmacology.org/download.jsp> | CC-BY-SA-4.0 | `data_pipeline/harvest_gtopdb.py` | ShareAlike |
| 96 | `gwosc` | far | 107,278 | <https://gwosc.org/api/v2> | CC-BY-4.0 | `data_pipeline/harvest_gwosc.py` |  |
| 97 | `mc_clustermat` | near | 105,317 | <https://doi.org/10.24435/materialscloud:76-n2> | CC-BY-4.0 | `data_pipeline/harvest_mc_clustermat.py` |  |
| 98 | `hea` | near | 100,841 | <https://github.com/CitrineInformatics/MPEA_dataset> | no license file; dataset released with the source paper | `data_pipeline/harvest_hea.py` | check terms before use |
| 99 | `jarvis_dft` | near | 92,872 | <https://doi.org/10.6084/m9.figshare.6815699> | public-domain (NIST) | `data_pipeline/harvest_jarvis_dft.py` |  |
| 100 | `nrel_atb` | near | 91,164 | <https://doi.org/10.25984/2377191> | CC-BY-4.0 | `data_pipeline/harvest_nrel_atb.py` |  |
| 101 | `matgo` | near | 91,132 | <https://github.com/ruiding-uchicago/InCrEDible-MaT-GO> | no license file; dataset released with the source paper | `data_pipeline/parsers/matgo.py` | check terms before use |
| 102 | `core_mof` | near | 89,523 | <https://zenodo.org/records/15055758> | CC-BY-4.0 | `data_pipeline/harvest_core_mof.py` |  |
| 103 | `calisol` | bridge | 82,231 | <https://github.com/Pele0599/CALiSol-23> | CC-BY-4.0 | `data_pipeline/harvest_calisol.py` |  |
| 104 | `wikipathways` | far | 81,471 | <https://www.wikipathways.org/> | CC0-1.0 | `data_pipeline/harvest_wikipathways.py` |  |
| 105 | `tcod` | near | 81,457 | <https://www.crystallography.net/tcod/> | CC0 | `data_pipeline/harvest_tcod.py` |  |
| 106 | `battery` | near | 79,071 | <https://doi.org/10.6084/m9.figshare.11888115> | CC-BY-4.0 | `data_pipeline/parsers/battery.py` |  |
| 107 | `tadf` | bridge | 78,172 | <https://doi.org/10.6084/m9.figshare.24004182.v1> | CC-BY-4.0 | `data_pipeline/harvest_tadf.py` |  |
| 108 | `bandgap` | near | 73,630 | <https://doi.org/10.6084/m9.figshare.14079863> | MIT | `data_pipeline/harvest_bandgap.py` |  |
| 109 | `disbiome` | far | 69,143 | <https://disbiome.ugent.be/> | CC0-1.0 | `data_pipeline/harvest_disbiome.py` |  |
| 110 | `mdf_wolverton_oxides` | near | 62,381 | <https://data.materialsdatafacility.org/foundry/wolverton_oxides_v1.1/Dataset_wolverton_oxides_v1.csv> | CC-BY-4.0 | `data_pipeline/harvest_mdf_wolverton_oxides.py` |  |
| 111 | `mc_nlo` | near | 51,929 | <https://doi.org/10.24435/materialscloud:wk-qm> | CC-BY-4.0 | `data_pipeline/harvest_mc_nlo.py` |  |
| 112 | `fetkg` | target | 46,454 | not public | not public | not included | device target graph of the panel |
| 113 | `twodmatpedia` | near | 45,468 | <https://github.com/migueldiascosta/2dmatpedia> | CC0 | `data_pipeline/parsers/twodmatpedia.py` |  |
| 114 | `hopv15` | near | 39,400 | <https://doi.org/10.6084/m9.figshare.1610063.v4> | CC-BY-4.0 | `data_pipeline/harvest_hopv15.py` |  |
| 115 | `mdf_elastic` | near | 36,848 | <https://data.materialsdatafacility.org/foundry/elastic_tensor_v1.1/Dataset_elastic_tensor_2015_v1.csv> | CC-BY-4.0 | `data_pipeline/harvest_mdf_elastic.py` |  |
| 116 | `drugcentral` | far | 36,138 | <https://drugcentral.org/download> | CC-BY-SA-4.0 | `data_pipeline/harvest_drugcentral.py` | ShareAlike |
| 117 | `ihp_sg13g2` | near | 32,166 | <https://github.com/IHP-GmbH/IHP-Open-PDK> | Apache-2.0 | `data_pipeline/harvest_ihp_sg13g2.py` |  |
| 118 | `mea` | near | 29,830 | <https://github.com/ruiding-uchicago/Applying-Machine-Learning-to-Boost-the-Development-of-High-performance-Membrane-Electrode-Assembly> | no license file; dataset released with the source paper | `data_pipeline/parsers/mea.py` | check terms before use |
| 119 | `dash` | near | 29,033 | <https://github.com/ruiding-uchicago/DASH> | CC0/CC-BY + MIT | `data_pipeline/parsers/dash.py` | check terms before use |
| 120 | `nubase` | near | 28,678 | <https://doi.org/10.1088/1674-1137/abddaf> | CC-BY-3.0 | `data_pipeline/harvest_nubase.py` |  |
| 121 | `raman_od` | near | 28,340 | <https://solsa.crystallography.net/rod/> | public-domain (CC0-equivalent) | `data_pipeline/harvest_raman_od.py` |  |
| 122 | `mc_biomass_ads` | near | 27,565 | <https://doi.org/10.24435/materialscloud:kr-m2> | CC-BY-4.0 | `data_pipeline/harvest_mc_biomass_ads.py` |  |
| 123 | `thermoelectric` | near | 27,510 | <https://doi.org/10.6084/m9.figshare.19658787> | CC-BY-4.0 | `data_pipeline/parsers/thermoelectric.py` + `harvest_thermoelectric.py` |  |
| 124 | `squadds` | near | 27,434 | <https://huggingface.co/datasets/SQuADDS/SQuADDS_DB> | MIT | `data_pipeline/harvest_squadds.py` |  |
| 125 | `asap7` | near | 26,835 | <https://github.com/The-OpenROAD-Project/asap7> | BSD-3-Clause | `data_pipeline/harvest_asap7.py` |  |
| 126 | `mdf_semidefects` | near | 21,152 | <https://doi.org/10.18126/oq93-9asv> | CC-BY-4.0 | `data_pipeline/harvest_mdf_semidefects.py` |  |
| 127 | `ambench` | near | 19,641 | <https://doi.org/10.18434/mds2-2933> | public-domain-nist-17usc105 | `data_pipeline/harvest_ambench.py` |  |
| 128 | `mibig` | far | 18,599 | <https://mibig.secondarymetabolites.org/download> | CC-BY-4.0 | `data_pipeline/harvest_mibig.py` |  |
| 129 | `mdf_dblperov` | near | 17,905 | <https://data.materialsdatafacility.org/foundry/double_perovskite_bandgap_v1.1/Dataset_double_perovskites_gap_v1.csv> | CC-BY-4.0 | `data_pipeline/harvest_mdf_dblperov.py` |  |
| 130 | `mdf_dielectric` | near | 17,562 | <https://data.materialsdatafacility.org/foundry/dielectric_constant_v1.1/Dataset_dielectric_constant_v1.csv> | CC-BY-4.0 | `data_pipeline/harvest_mdf_dielectric.py` |  |
| 131 | `nanomine` | near | 17,281 | <https://github.com/nfinan/xmlfiles> | CC-BY | `data_pipeline/parsers/nanomine.py` + `harvest_nanomine.py` |  |
| 132 | `mc_creep` | near | 17,069 | <https://doi.org/10.24435/materialscloud:99-xr> | CC-BY-4.0 | `data_pipeline/harvest_mc_creep.py` |  |
| 133 | `hepdata` | near | 15,466 | <https://www.hepdata.net> | CC0 | `data_pipeline/harvest_hepdata.py` |  |
| 134 | `atnf_psr` | far | 15,185 | <https://www.atnf.csiro.au/research/pulsar/psrcat/> | GPL-3.0-or-later | `data_pipeline/harvest_atnf_psr.py` | check terms before use; ShareAlike |
| 135 | `co2rr` | near | 14,912 | <https://github.com/ruiding-uchicago/CO2RR_Machine-Learning> | no license file; dataset released with the source paper | `data_pipeline/parsers/co2rr.py` | check terms before use |
| 136 | `pem_electrolyzer` | near | 13,961 | <https://github.com/ruiding-uchicago/PEM_Electrolyzer> | no license file; dataset released with the source paper | `data_pipeline/parsers/pem_electrolyzer.py` | check terms before use |
| 137 | `enanomapper` | near | 13,447 | <https://apps.ideaconsult.net/> | CC-BY | `data_pipeline/parsers/enanomapper.py` + `harvest_enanomapper.py` |  |
| 138 | `fatigue_cma` | near | 12,930 | <https://doi.org/10.6084/m9.figshare.23007362> | CC-BY-4.0 | `data_pipeline/harvest_fatigue_cma.py` |  |
| 139 | `mdf_piezo` | near | 10,319 | <https://data.materialsdatafacility.org/foundry/piezoelectric_tensor_v1.1/Dataset_piezoelectric_tensor_v1.csv> | CC-BY-4.0 | `data_pipeline/harvest_mdf_piezo.py` |  |
| 140 | `exomol` | bridge | 8,532 | <https://www.exomol.com/> | CC-BY-SA-4.0 | `data_pipeline/harvest_exomol.py` | ShareAlike |
| 141 | `mc_sssp` | near | 8,307 | <https://doi.org/10.24435/materialscloud:f3-ym> | CC-BY-4.0 | `data_pipeline/harvest_mc_sssp.py` |  |
| 142 | `gf180mcu` | near | 7,904 | <https://github.com/google/gf180mcu-pdk> | Apache-2.0 | `data_pipeline/harvest_gf180mcu.py` |  |
| 143 | `zif_orr` | near | 7,896 | <https://github.com/ruiding-uchicago/ZIF-ORR-machine-learning> | no license file; dataset released with the source paper | `data_pipeline/parsers/zif_orr.py` | check terms before use |
| 144 | `sky130` | near | 7,511 | <https://github.com/google/skywater-pdk-libs-sky130_fd_pr> | Apache-2.0 | `data_pipeline/harvest_sky130.py` |  |
| 145 | `pemfc_npmc` | near | 7,503 | <https://github.com/ruiding-uchicago/Designing-AI-aided-analysis-and-prediction-models-for-nonprecious-metal-electrocatalyst-based-proton> | no license file; dataset released with the source paper | `data_pipeline/parsers/pemfc_npmc.py` | check terms before use |
| 146 | `hymarc` | near | 7,422 | <https://datahub-hymarc.nlr.gov/> | public (DOE HyMARC data hub) | `data_pipeline/harvest_hymarc.py` | check terms before use |
| 147 | `obelix` | near | 6,869 | <https://github.com/NRC-Mila/OBELiX> | CC-BY-4.0 | `data_pipeline/harvest_obelix.py` |  |
| 148 | `noaa_volcano` | near | 6,202 | <https://doi.org/10.7289/V5JW8BSH> | US-Gov-PD | `data_pipeline/harvest_noaa_volcano.py` |  |
| 149 | `khazana` | bridge | 5,365 | <https://doi.org/10.5061/dryad.5ht3n> | CC0-1.0 | `data_pipeline/harvest_khazana.py` |  |
| 150 | `mkg` | near | 1,794 | <https://github.com/MasterAI-EAM/Material-Knowledge-Graph> | no license statement found | `data_pipeline/parsers/mkg.py` + `harvest_mkg.py` | check terms before use |
