# degradable_ester_placement

Cleavable tert-butyl ester placement on a luminescent polymer repeat unit: a shortlist of six placements selected on a thermal elimination barrier against a measured pyrolysis band and on a matched ester-versus-parent excitation shift.

- Decision status: `design_selected`
- Engines: `ester_elimination_barrier`, `conjugated_monomer_excitation`
- Claim boundary: A SELECTED SHORTLIST of six ester placements simultaneously in a declared degradable barrier regime and optically innocent of the emitting backbone -- a set, NOT a single selected placement, NOT a barrier ordering, and not a polymer.

Six ester placements are selected as a shortlist from 33 declared ester/parent pairs. All 33 sit in the degradable barrier regime (E_a at or below the top of the measured gas-phase pyrolysis band for tert-butyl esters) and six also leave the brightest vertical excitation and the frontier gap of the emitting backbone unmoved. The ordering within the six is withheld on a measured run-to-run instability of the UMA saddle search.

## Inputs

Engine inputs: the ester-placement shelf in `workers/_ester_library.py` and `workers/_ester_library_extra.json`, both in this repository.

The study's job definitions and retained records are not part of this repository.
`THIRD_PARTY.md` and `ENVIRONMENTS.md` at the verifier root describe where each input
comes from and how each engine reads it.
