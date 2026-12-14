# Sources and provenance

## Local solver and fixture provenance

RASPA3 is pinned to upstream commit
`994c371939e7f10e8c1776d67151ee05943d9f2d` (`v3.0.30`). Fixture files were
copied byte-for-byte from these read-only upstream examples:

- MFI: `examples/basic/12_mc_henry_coefficient_of_co2_n2_methane_in_mfi/`
- IRMOF-1: `examples/non_basic/1_mc_adsorption_binary_mixture_co2_ch4_in_irmof_1/`

The local copies are under `fixtures/`. Their eight fixed SHA-256 values are
asserted in `test_acceptance.py`; every run directory also stores copied fixture
hashes. The RASPA binary hash, upstream commit, pyGAPS interpreter and module
hashes, and RUPTURA interpreter and module hashes are in `manifest.json`.

The CIF headers cite van Koningsveld, van Bekkum, and Jansen, Acta Cryst. B43,
127-132 (1987) for MFI and Eddaoudi et al., Science 295, 469-472 (2002), DOI
[10.1126/science.1067208](https://doi.org/10.1126/science.1067208), for IRMOF-1.

## Primary method references

- Dubbeldam et al., RASPA molecular simulation software, DOI
  [10.1080/08927022.2015.1010082](https://doi.org/10.1080/08927022.2015.1010082).
- Myers and Prausnitz, ideal adsorbed solution theory, DOI
  [10.1002/aic.690110125](https://doi.org/10.1002/aic.690110125).
- Iacomi and Llewellyn, pyGAPS, DOI
  [10.1007/s10450-019-00168-5](https://doi.org/10.1007/s10450-019-00168-5).
- Dubbeldam et al., RUPTURA breakthrough and IAST code, DOI
  [10.1080/08927022.2023.2202757](https://doi.org/10.1080/08927022.2023.2202757).

## Force-field references carried by the fixtures

- Bai, Tsapatsis, and Siepmann, TraPPE-zeo for all-silica zeolites, DOI
  [10.1021/jp4074224](https://doi.org/10.1021/jp4074224).
- Garcia-Sanchez et al., transferable CO2 force field for zeolites, DOI
  [10.1021/jp810871f](https://doi.org/10.1021/jp810871f).
- Martin, Thompson, and Nenoff, methane/silicalite DACNIS model, DOI
  [10.1063/1.1360256](https://doi.org/10.1063/1.1360256).
- Dubbeldam et al., IRMOF force-field source cited by the official fixture, DOI
  [10.1002/anie.200700218](https://doi.org/10.1002/anie.200700218).
- Dubbeldam et al., adsorption sites of light gases in IRMOF-1, DOI
  [10.1016/j.fluid.2007.07.042](https://doi.org/10.1016/j.fluid.2007.07.042).
- Babarao et al., comparative CO2/CH4 Monte Carlo study in silicalite and
  IRMOF-1, DOI [10.1021/la062289p](https://doi.org/10.1021/la062289p).

These references explain the inherited fixture parameterization; they do not
replace the actual raw reports saved by this sidecar and do not imply that the
short screening runs reproduce literature or experiment quantitatively.
