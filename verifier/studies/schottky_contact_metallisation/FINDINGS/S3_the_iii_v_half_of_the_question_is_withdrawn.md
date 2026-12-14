# S3 -- Both III-V semiconductors on the shelf are out of envelope at every useful doping

## What was intended and what happened

The natural low-barrier ohmic contact is on a III-V: n-In0.53Ga0.47As takes barrier heights
around 0.2 eV and is the standard answer to "which semiconductor gives me an ohmic contact
without heroic doping". The shelf carries it (`semiconductor_code = 3`) and n-GaAs
(`code = 1`), so both were put on the grid.

Both are refused at every doping a real contact uses. MEASURED at 300 K, phi_b = 0.25 eV:

| semiconductor | N_d (cm^-3) | eta = (E_F - E_c)/kT | verdict |
|---|---|---|---|
| n-GaAs | 1e18 | 1.62 | supported |
| n-GaAs | 2e18 | 3.06 | supported |
| n-GaAs | 5e18 | 6.02 | **out_of_scope** |
| n-GaAs | 8e18 | 8.32 | out_of_scope |
| n-GaAs | 1e19 | 9.69 | out_of_scope |
| n-In0.53Ga0.47As | 1e18 | 3.17 | supported |
| n-In0.53Ga0.47As | 2e18 | 5.30 | **out_of_scope** |
| n-In0.53Ga0.47As | 5e18 | 9.98 | out_of_scope |
| n-In0.53Ga0.47As | 1e19 | 15.9 | out_of_scope |

The refusing gate is `doping_below_the_heavy_degeneracy_limit`, against the default
`max_reduced_fermi_level = 4.0`. The cause is physical and is not a tuning accident: a
density-of-states mass of 0.041 m0 (InGaAs) or 0.067 m0 (GaAs) against silicon's 1.09 m0
puts N_c two to three orders lower, so the bulk becomes degenerate roughly two decades
below the silicon doping at which it does. The engine's ceiling exists because a rigid
parabolic single band with no band-gap narrowing stops describing the bulk above it, and
that is just as true for InGaAs as for silicon -- more so.

## Consequence

**The III-V half of the question is withdrawn, not answered.** No InGaAs or GaAs
metallisation appears in `selected_design`, and the `claim_boundary` says so. What is in
the study instead is n-4H-SiC, which is inside the envelope up to 1e20 cm^-3 and where the
window question actually bites, because a wide-gap semiconductor's barriers are high.

## The asymmetry worth naming

The engine refuses a CALLER at n-Si 2e20 cm^-3 (eta = 4.2217) while its own internal
`padovani_stratton_tunnelling_law_at_three_doping_points` probe evaluates the engine at
n-Si 2e20 cm^-3 and 300 K. The probe is fixed and caller-independent by design -- that is
stated in the worker and is the right call for a verification leg -- but the result is that
one of the four reference gates is anchored at a point the engine will not let anybody ask
about. That is not wrong, and it is worth a reader knowing.

An InGaAs contact at 2e18 cm^-3 IS answerable: `results/E_other_semiconductors/G_mat3_nd1e18.json`
gives rho_c = 9.428e-06 ohm cm^2 at phi_b = 0.25 eV -- a decade outside the 1e-6 target.
Reaching the target on InGaAs needs either a lower barrier than 0.25 eV or a higher doping,
and the second route is the one the engine refuses.
