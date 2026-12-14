# Primary sources and pinned snapshots

## Peer-reviewed article and data

- Wang et al., *Nature Water* (2025), DOI
  [10.1038/s44221-025-00505-9](https://doi.org/10.1038/s44221-025-00505-9).
- Public Figshare source data, DOI
  [10.6084/m9.figshare.29906609.v1](https://doi.org/10.6084/m9.figshare.29906609.v1),
  CC BY 4.0. The downloaded archive MD5 is
  `e5958c4bd1051c364d508977f74a507b`.
- The three publisher XLSX files are byte-identical to their Figshare archive
  members. SHA-256 values are:
  - Fig. 1: `a627f823782d5925e325d87bcb0b256a428951083399f0328fe4e124b7cf7935`
  - Fig. 2: `da078bfb65c2f81dd7b8243c46965f6aabdb0ee73c1958fc942fa6ce70a97e06`
  - Fig. 3: `0eeab1a998c29d63c69180baaedad034d4391cf0b4c4efbdf0c6a4e756dabb8f`

## Author simulation repository

- [Ferg-Lab/Cyclodextrin-PFAS_Simulations](https://github.com/Ferg-Lab/Cyclodextrin-PFAS_Simulations),
  MIT license, pinned commit
  `c9c70060a47e53921d95f2cc36f55596e2d04329` (2025-08-01).
- Only the license, README, analysis code/notebook, beta-CD structure/topology,
  PFOS structure, SDS/TCAA structures/topologies, and relevant starting/plumed
  files are used. Git blob hashes are checked against the pinned tree.

## Text/table claim source

- Public ChemRxiv v1 preprint DOI
  [10.26434/chemrxiv-2024-6q6q5](https://doi.org/10.26434/chemrxiv-2024-6q6q5),
  CC BY-NC 4.0, supplies exact Table 1 beta-CD enhanced-sampling values and
  protocol details absent from the XLSX files.

The source files themselves are not distributed with this repository. Fetch them
into `sources/raw/` from the DOIs and the pinned commit above.
`outputs/SOURCE_INVENTORY.json` records URLs, licenses, file hashes, archive
identity checks, and pinned Git blob hashes, so each fetched file can be checked
byte for byte.
