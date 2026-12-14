# conjugated_monomer_descriptor_coverage

Conjugated monomers whose brightest TD-DFT transition falls inside a 350-800 nm plate-reader window: 32 shelf monomers selected, with a matched-level cross-code validation against 31 published Gaussian 16 rows.

- Decision status: `design_selected`
- Engines: `conjugated_monomer_excitation`
- Claim boundary: A SELECTED CANDIDATE SET of 32 monomers, chosen on where their brightest computed transition falls relative to the window the campaign's own spectrometer measures, plus the cross-code residual that makes that criterion trustworthy.

32 of 144 shelf monomers are selected on a brightest vertical excitation inside the 350-800 nm measurement window. The criterion is validated code-against-code against 31 published Gaussian 16 reference rows at matched level of theory: 28 of 30 sit inside the pre-registered 12 nm window, with the residual reported and never subtracted.

## Inputs

Engine inputs: the 31-monomer Gaussian 16 reference table (`workers/_monomer_library_bulk.tsv`) and the extended monomer shelf (`workers/_monomer_library_extra.json`).

The study's job definitions and retained records are not part of this repository.
`THIRD_PARTY.md` and `ENVIRONMENTS.md` at the verifier root describe where each input
comes from and how each engine reads it.
