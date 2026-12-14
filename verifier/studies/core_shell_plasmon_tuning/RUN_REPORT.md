# core_shell_plasmon_tuning — run report

Engine: `mie_coated_sphere` (exact Aden–Kerker coated-sphere series, Bohren & Huffman
eq. 8.2, on the shelved Rakic Drude–Lorentz permittivity).
Interpreter: the lane venv. 50 records, 41 `supported`, 9 `out_of_scope` (all nine are the
engine refusing a two-peaked spectrum or a peak outside the scan window — kept, not deleted).

## What was run, in the order it was run

| leg | records | what it is |
|---|---|---|
| exploratory sweep (scratch, not shipped) | 294 | find where the peak lives at all; established the direction of each material pair |
| tuning-range grid (scratch, extremes shipped as `B_`) | 1122 | 6 material pairs × 17 core diameters × 11 shell thicknesses, 400–1400 nm / 401 points; 402 came back `supported` |
| `results/A_target_locus/` | 14 | shell thickness bisected onto 808.0 nm at fixed core diameter, for the two pairs that can reach it |
| `results/B_tuning_range/` | 12 | the blue and red edge of every pair's supported range, re-run through `src/lane.run_one` |
| `results/C_geometry_sensitivity/` | 9 | ±1 nm shell and +2 nm core around each selected geometry |
| `results/D_grid_refinement/` | 3 | the declared 401-point grid doubled to 801 on each selected geometry |
| `results/E_engine_reference/` | 3 | the engine's own registered reference geometries on the **registry default** window |
| `results/F_boundary/` | 9 | on-target geometries the engine refuses, plus the gold-core ceiling probes |

Every record was produced by `src/lane.run_one`, with the engine's `ENTRY` injected into
`lane.ENGINES` **in memory** from `_registry_fragments/mie_coated_sphere.py`. Nothing under
`src/` was edited; `src/engines.py`, `src/contract.py`, `src/lane.py`, `studies/index.json`
and `studies/portfolio.py` are byte-identical to how they were found.

## The bisection

The engine's observable is the parabolic interpolant of a grid maximum, so it is a smooth
function of shell thickness at a fixed grid. For each core diameter the thickness bracket
was found on a 17-rung ladder and then halved until

    |peak − 808.0 nm| ≤ that run's own published uncertainty half_width

which is the engine's joint wavelength-grid and multipole-order truncation ladder, widened
onto its grid-free Brent maximum. The largest residual offset anywhere on the locus is
9.94e-04 nm, on the silica/silver 50 nm core, whose own half-width is 1.458e-03 nm; the
widest half-width on the locus is 2.49e-03 nm and the narrowest 7.64e-05 nm.

## Numbers a reader should check first

| | core 70 nm / Au 5.9904 nm | core 80 nm / Au 7.1674 nm | core 80 nm / Ag 5.5602 nm |
|---|---|---|---|
| peak (nm) | 807.9999033 | 807.9999967 | 807.9999464 |
| published half-width (nm) | 1.295e-03 | 8.371e-04 | 6.836e-04 |
| ladder half-width before widening (nm) | 1.136e-03 | 7.377e-04 | 6.101e-04 |
| absorbed fraction 1 − albedo | 0.6471 | 0.5408 | 0.4795 |
| C_abs (nm²) | 39899 | 43359 | 43726 |
| FWHM (nm) | 84.05 | 98.37 | 91.04 |
| +1 nm shell moves the peak (nm) | −33.39 | −26.95 | −42.72 |
| −1 nm shell moves the peak (nm) | +45.17 | +34.87 | +58.45 |
| +2 nm core moves the peak (nm) | +8.50 | +7.60 | +9.16 |
| 401 → 801 grid moves the peak (nm) | +2.77e-04 | +1.84e-04 | +1.64e-04 |

The engine's reference geometries reproduce exactly: the registry default silica-core
gold-shell nanoshell returns **680.3584306219055 nm** with half-width
**6.6158e-04 nm** (the fragment's own reference values), a solid 40 nm gold sphere
**526.4939216637996 nm** and a solid 40 nm silver sphere **423.1272182352791 nm**, the last
two being the only configurations in which the Fröhlich gate is applicable
(gaps 5.0305 nm and 0.3612 nm against the −2 n_host² root).

## How to re-check it

    cd studies/core_shell_plasmon_tuning
    ../../.venv-lane/bin/python -B tools/verify_plasmon_tuning.py

36 checks, all of which re-derive from the records; the decision file is the thing under
test. The tool was mutation-tested with 21 tampers (inflate a published absorbed fraction,
re-stamp `decision_sha256` after doing it, drop or pad the frontier, claim a metal-core pair
reaches the target, shrink a shortfall, divide the sensitivity by 1000, divide the ranking quantity's measured grid movement by
100, forge an evidence hash, break the bindings, edit a record's peak with and without re-stamping
`result_sha256`, widen a half-width so an off-target run would pass, swap the `*_at_peak`
secondaries back to the grid-maximum column, change an engine reference number, loosen a
tolerance inside a record, and five separate single-cell edits to the locus CSV).
**All 21 were caught by a named check.** The first version of the tool missed one of them —
a CSV column it did not recompute — and that is why it now asserts that no CSV column goes
unrecomputed.
