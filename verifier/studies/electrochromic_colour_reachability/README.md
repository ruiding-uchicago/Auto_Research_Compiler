# electrochromic_colour_reachability

Colour reachability of measured electrochromic solution spectra once the optical-density axis is restored: one sample and one dilution selected, and the CIEDE2000 cost of that axis.

- Decision status: `design_selected`
- Engines: `solution_colour_metric`
- Claim boundary: A SELECTED SAMPLE AND INSTRUMENT SETTING -- one measured spectrum re-diluted to a named optical density -- plus a reachability count and a measured cost for one erased experimental axis, over 36 spectra that were actually measured.

One measured sample and one dilution are selected: re-diluted along the optical-density axis, it reaches its colour target inside the pre-registered 2.3 dE00 threshold. The optical-density axis is material for every spectrum in the measured set.

## Inputs

Engine inputs: the 36 measured absorbance spectra (`workers/_colorimetry_spectra_bulk.tsv`) and the CIE colour tables listed in THIRD_PARTY.md.

The study's job definitions and retained records are not part of this repository.
`THIRD_PARTY.md` and `ENVIRONMENTS.md` at the verifier root describe where each input
comes from and how each engine reads it.
