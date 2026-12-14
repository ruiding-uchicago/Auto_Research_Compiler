# Data sources

`records.jsonl.gz` is computed output of the OmniPhysVerifier engines. Every observable,
interval, verdict, check and diagnostic in it was produced by the sweeps described in
`README.md`, and the file ships under the repository's data license.

Some records also carry the material descriptors a sweep fed to its engine. Those values
come from the public databases below, each released under a license that permits
redistribution with attribution.

| sweeps | fields | source | license |
|---|---|---|---|
| `S00`, `S04` (records with `params.source = "c2db"`) | `candidate`, `params.name`, `params.channel_name`, `params.gap_pbe_eV`, `params.effective_mass_m_e` | C2DB, the Computational 2D Materials Database: M. N. Gjerding et al., *2D Mater.* 8, 044002 (2021), doi:10.1088/2053-1583/ac1059; distributed through the Computational Materials Repository, https://cmr.fysik.dtu.dk | CC BY-SA 4.0. These fields are redistributed under the same license. |
| `S02`, `S08`, `S09`, `S14`, `S17` to `S21` | material formula and the electronic, dielectric, optical and elastic descriptors in `params` (band gap, energy above hull, dielectric constants and the refractive index derived from them, Young's modulus, Poisson ratio) | Bulk crystals retrieved through OPTIMADE (https://www.optimade.org) from the Materials Project (https://materialsproject.org), JARVIS-DFT (https://jarvis.nist.gov), OQMD (https://oqmd.org) and Alexandria (https://alexandria.icams.rub.de) | CC BY 4.0 (Materials Project, OQMD, Alexandria; JARVIS-DFT releases on figshare, under the NIST open license) |
| `S24` | `params.framework`, `params.formula`, `params.shortest_cell_A`, `params.unit_cell_g_per_mol` | CoRE MOF 2019: Y. G. Chung et al., *J. Chem. Eng. Data* 64, 5985 (2019), doi:10.1021/acs.jced.9b00835; https://zenodo.org/records/3677685 | CC BY 4.0 |
| `S25`, GPU `pack2/job_e` | framework type codes only (for example `IZA_FAU`) | Framework type codes assigned by the Structure Commission of the International Zeolite Association, Database of Zeolite Structures, https://www.iza-structure.org/databases/ | Identifiers only. Structure data and framework properties from the database are not redistributed; `verifier/THIRD_PARTY.md` (Part 2) gives the scripts that fetch them. |

All other inputs in `params` are design variables chosen by the sweeps (thicknesses,
loads, porosities, pressures, pose and supercell indices), elemental symbols, or molecules
written for the verifier (receptor names and SMILES, guest and analyte codes), released
under the repository's data license. The molecular library behind the guest and analyte
codes is listed in `verifier/THIRD_PARTY.md`.
