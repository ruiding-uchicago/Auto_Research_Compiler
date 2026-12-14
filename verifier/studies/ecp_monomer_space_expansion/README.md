# ecp_monomer_space_expansion

Extending a 31-column DFT descriptor table from 31 to 286 conjugated monomers, and ranking comonomer pairs in the green colour region.

- Decision status: `design_selected`
- Engines: `conjugated_monomer_excitation`, `solution_colour_metric`
- Claim boundary: A DESCRIPTOR TABLE for 286 monomers in their own column format, and a ranked shortlist of comonomer pairs their own surrogate places in the green region.

The 31-column DFT descriptor table is computed for 286 monomers in the published column order, and 178 comonomer pairs are ranked in the green region by a published colour surrogate run unmodified over the enlarged inventory.

## Inputs

Engine inputs: the 31-monomer descriptor table, the extended monomer shelf and the published colour-surrogate checkpoint.

The study's job definitions and retained records are not part of this repository.
`THIRD_PARTY.md` and `ENVIRONMENTS.md` at the verifier root describe where each input
comes from and how each engine reads it.
