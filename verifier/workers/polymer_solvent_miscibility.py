#!/usr/bin/env python3
"""The temperature at which a semi-crystalline polymer is thermodynamically allowed to
dissolve in a binary solvent mixture, from Flory-Huggins with a Flory
melting-point-depression criterion.

WHY THIS ENGINE EXISTS
----------------------
Nothing in this lane will tell you whether a candidate polymer can be got into solution at
all, which is the first question anybody asks of a polymer before any of the 40 engines
here can be pointed at it. `_polymer_library.py` shelves 250 polymers and says in its own
opening that NO ENGINE READS IT; `solution_chemistry` is a binary salt in water;
`nafion_water_diffusion` knows one polymer and one counterion. A dissolution boundary is
the gate every solution-processed route passes through first, and it was missing.

WHAT IS SOLVED, AND WHAT CHI IS
-------------------------------
Flory's melting-point-depression criterion for a crystalline polymer in equilibrium with a
mixed amorphous phase,

    1/T - 1/Tm_c = (R Vu / (dH_u V1)) (phi1_eff - chi_mix(T) phi1_eff^2)

with three terms layered onto it, each of which is a named parameter and none of which is
hidden in a default:

  * a GIBBS-THOMSON lamellar term, Tm_c = Tm0 (1 - 2 sigma_e / (dH_v l)). The crystal that
    the diluent has to melt is a finite lamella, not an infinite one, and the difference is
    not small: 20 nm of polyethylene melts 12.7 K below the equilibrium 414.6 K.
  * a CRYSTALLINITY term. The crystal is impenetrable to solvent, so the diluent mixes only
    with the amorphous fraction and the composition the Flory-Huggins chemical potential
    sees is enriched: phi1_eff = phi1 / (phi1 + (1 - Xc) phi2). At Xc = 0 it is phi1; at
    Xc -> 1 it is 1.
  * a BINARY-SOLVENT mixing rule, the single-liquid (Scott) form
    chi_mix = psi_A chi_PA + psi_B chi_PB - psi_A psi_B chi_AB, whose cross term is what
    lets two non-solvents have a mixture that dissolves, and which reduces to each pure chi
    at its own endpoint identically.

CHI IS DECLARED, NOT PREDICTED, AND THAT IS THE POINT RATHER THAN THE COMPROMISE. This
engine was originally scoped around COSMO-RS through `opencosmorspy`, which is installed in
no interpreter on this machine and is not on PyPI. It would not have been the better
answer. A COSMO-RS activity coefficient for a semi-crystalline polymer in a mixed solvent
is itself the quantity in doubt in this regime, and it would have arrived with no error bar
and no way to make one. A declared chi with a declared uncertainty propagated through the
boundary solve says exactly how much of the answer belongs to the caller, which is the
finding. Nothing in this lane computes an activity coefficient of anything and this engine
does not pretend to. numpy and scipy only.

Because chi(T) = chi_ref[(1 - f_H) + f_H T_ref/T] is linear in 1/T, and the melting
criterion is linear in 1/T, THE BOUNDARY IS ALGEBRAIC. The published value is the closed
form. An own-written bisection ladder and scipy.optimize.brentq are run on the criterion
anyway, because evaluating a closed form cannot catch the case where the algebra and the
criterion it claims to invert have drifted apart -- see the mutation evidence below.

WHERE THE INTERVAL COMES FROM, AND WHAT IT IS NOT
-------------------------------------------------
The original scoping of this engine proposed "+-2 RMS of held-out residuals from n = 2" and
then, in its own final gate, suggested declaring a floor "for example +-8 K". There is no
member of `contract.UNCERTAINTY_KINDS` for a pre-registered floor, and there should not be:
it is an assumed error bar published in the flattering direction, which is the one failure
this lane's uncertainty vocabulary was written to stop. Neither is published here.

What is published is a MEASURED `sensitivity_interval`: the boundary re-solved with both
polymer-solvent chi parameters shifted coherently by the caller's declared chi uncertainty,
which is the worst case for a mixed solvent and is two more closed-form solves. On the
default case (HDPE at phi2 = 0.05 in 70/30 toluene/p-xylene, chi = 0.40 +- 0.05, f_H = 0.5,
Xc = 0.60, l = 20 nm) that is [371.8620, 375.3725] K about 373.6127 K -- a half-width of
1.7552 K, all of it the chi.

There is no discretization term, and a discretization interval here would be a lie in the
flattering direction: the bisection ladder reproduces the closed form to 1.4e-10 K and
brentq to 0.0 K exactly, so a number near machine precision would be published as though it
were the accuracy of the answer. The ladder IS computed and IS published, in the
diagnostics, as the evidence that the numerics are not what limits this.

The interval is then widened onto an INDEPENDENT chi: a Hansen regular-solution estimate
from solubility parameters alone, chi = 0.34 + V1 (dDelta)^2 / RT, which needs no declared
chi anywhere. On the default case it lands at 375.4705 K -- 1.8579 K away, and 0.098 K
OUTSIDE the declared-chi band, so `the_declared_chi_uncertainty_covers_an_independent_chi_
estimate` comes back a warning on the shipped defaults. A declared band that does not
contain an independent estimate of the same quantity is a statement about the caller's
confidence, not about the answer, and the two terms are published as their own named
secondaries so a study can rebuild whichever bar it wants without another engine call. Where
`chi_uncertainty` is declared 0 the observable carries `not_established` with the reason, and
the Hansen boundary is still published beside it.

THAT COVERAGE GATE IS NOW GRADED NO WORSE THAN A WARNING, AND THE TEETH MOVED. No gate was
removed, but one was re-graded, and this is the reason. An independent review found that the
coverage gate -- the only gate that confronted this engine's chi with a second model -- could
be silenced by declaring a LOOSER input: at `chi_uncertainty = 0.10` the shipped defaults'
warning disappears entirely while the two chi models stay exactly 1.8579 K apart, and the
same move widens the published interval. A caller was rewarded twice for declaring less
confidence. The failable confrontation is therefore
`the_two_chi_models_put_the_boundary_within_the_declared_spread`, which measures the distance
between the declared-chi boundary and the Hansen boundary, DOES NOT READ `chi_uncertainty` at
all, and is graded against `chi_model_spread_tolerance_K`: passed to half of it, warning to
it, failed beyond. That default was 40 K against a measured 1.86 K spread -- 22x loose, which
the review called out -- and is 20 K here. Measured: the defaults 1.86 K, PVDF/NMP 2.86 K,
iPP/decalin 4.20 K and iPS/chloroform 7.73 K pass; PTFE/n-hexane at 28.94 K, PLLA/1,4-dioxane
at 50.28 K, PET/DMSO at 54.95 K and PEO/water at 297.92 K fail. It is still a DECLARED bar
and not a measurement, and agreement across it is two models agreeing, not evidence that
either is right.

WHAT THE REFERENCE GATES MEASURED
---------------------------------
On the default case:

  zero diluent -> the lamellar crystal melting point        residual 0.0 K   (exact)
  zero diluent + infinite lamella -> published Tm0 414.6 K  residual 5.7e-14 K
  Tm_c vs an independently written Gibbs-Thomson solve      residual 5.7e-14 K
  pure solvent A declared two ways -> same boundary         residual 0.0 K   (exact)
  phi1_eff at Xc = 0 and Xc = 1 -> phi1 and 1               residual 0.0   (exact)
  dilute limit -> van 't Hoff cryoscopy R Tm_c^2 x1/dH_u    1.192e-06 relative
  mixing rule at psi_A = 1 and psi_A = 0 -> each pure chi   0.0   (exact)
  Flory-plot inversion -> published dH_u 4110 J/mol         4109.417, 1.418e-04 relative
  Flory-plot inversion -> chi_mix(Tm_c) = 0.348383          0.351962, 3.58e-03
  bisection (40 halvings) and brentq vs the closed form     1.41e-10 K and 0.0 K
  declared chi vs an independent Hansen chi                 1.8579 K apart

At chi_enthalpic_fraction = 0, where the Flory plot is exactly linear, the same inversion is
EXACT: PVDF at Xc = 0.45 and l = 15 nm in pure NMP at chi = 0.35 recovers dH_u =
6699.999999999898 J/mol against the shelf's published 6700 (1.52e-14 relative) and chi =
0.35000000000009535 against the declared 0.35. That case is the tightest published-number
confrontation in this engine, and its boundary is 412.2748 K.

The Flory-plot leg is the one that reaches a handbook number rather than a limit of this
engine's own algebra: plotting (1/Tm - 1/Tm_c)/phi1 against phi1 and reading dH_u off the
intercept is how the published heat of fusion was MEASURED in the first place. It recovers
4110 J/mol to one part in 7000, and the residual is the curvature a temperature-dependent
chi puts into a plot that is exactly linear only at f_H = 0.

WHAT THAT LEG IS BLIND TO, AND IT WAS OVERSOLD HERE BEFORE. An earlier version of this
docstring called it a confrontation of "the whole chain -- k, Vu/V1, the Gibbs-Thomson
Tm_c, the enthalpic part of chi". IT DOES NOT TEST Tm_c. The plot's ordinate is
(1/Tm - 1/Tm_c)/phi1, so however Tm_c was built it subtracts out to first order, and an
independent review demonstrated this by execution: flipping the Gibbs-Thomson sign and
dropping rho_c from dH_v both leave this leg passing with zero caught. What it confronts is
k = R Vu/(dH_u V1), the Vu/V1 ratio, the mixed molar volume and the fit. The Gibbs-Thomson
block is confronted by its own leg, added for exactly that reason and listed above. Nor is
the right-hand side of the comparison a measurement of THIS system: it is the same shelf row
the boundary was computed from, so the leg is a consistency test against a handbook constant
and not against a measured depression curve.

THE SCOPING'S FIRST REFERENCE GATE WAS WRONG AND IS NOT IMPLEMENTED AS WRITTEN. It asked
that "the athermal limit chi = 0 reduce to the crystalline melting point, exactly". It does
not: the Flory depression term is k(phi1 - chi phi1^2) and chi only ever REDUCES it, so
chi = 0 is the point of LARGEST depression -- 359.8584 K here against 373.6127 K at the
declared chi. The limit that reduces to the crystalline melting point exactly is zero
DILUENT, and that is what is gated, to 0.0 K. chi = 0 is gated too, as the extremum it
actually is, which is the gate that catches a sign slip on the enthalpic term.

WHAT WOULD MAKE THIS WRONG, MEASURED BY BREAKING IT
---------------------------------------------------
THE EARLIER VERSION OF THIS SECTION CLAIMED MORE COVERAGE THAN THE GATE SHEET HAD, and the
sentence is gone rather than softened. It reported four mutations with "the gate that caught
each is named" and disclosed one survivor. An independent review ran a seven-mutation
battery through `lane.run_one` on scratch copies and FOUR survived with verdict = supported
and zero failed gates: three of them were undisclosed. The battery, its measured effect and
what happens now:

  * M1, flipping the sign of the Gibbs-Thomson term (+21.53 K on the defaults, 373.61 ->
    395.14 K; +14.13 K on PVDF/NMP). SURVIVED before, disclosed but ungated. NOW CAUGHT by
    `the_lamellar_melting_point_matches_an_independently_written_gibbs_thomson_solve`,
    which re-derives the lamellar melting point from the shelf rows with the sign carried by
    a subtraction and re-solves the same balance by bisection. Measured: Tm_c 427.3349 K
    against 401.8651 K both ways, residual 25.5 K against a bar of 4.15e-07 K, and the
    verdict falls from supported to inconclusive.
  * M2, phi1_eff = phi1/(phi1 + Xc phi2) instead of (1 - Xc) phi2 -- the crystallinity
    entering the amorphous enrichment the wrong way round (+0.12 K on the defaults, +3.90 K
    at Xc = 0.9, phi2 = 0.30). SURVIVED before, UNDISCLOSED. NOW CAUGHT by
    `the_amorphous_enrichment_has_the_crystallinity_the_right_way_round`, which is the pair
    of exact limits the wrong form violates by phi2 at both ends, plus the monotonicity it
    inverts. Measured: phi1_eff(0) = 1.000000 against phi1 = 0.950000 and phi1_eff(1) =
    0.950000 against 1, worst error 0.05, the Xc scan running DOWNWARDS from 1.000000 to
    0.952381, and the verdict falls from supported to contradicted.
  * M3, swapping the psi weights in the ideal-additivity mixed molar volume, v1_mix =
    psi_B V_A + psi_A V_B (+1.49 K on the defaults; +3.75 K at psi_a = 1, where the run is
    100 % toluene while V1 is p-xylene's molar volume). SURVIVED before, UNDISCLOSED -- the
    endpoint gate named `the_binary_solvent_mixing_rule_reduces_to_each_pure_solvent_chi`
    probes chi_mix only and never V1. NOW CAUGHT by
    `a_pure_solvent_boundary_does_not_depend_on_the_absent_second_solvent`. Measured on the
    defaults: pure toluene declared as psi_a = 1 gives 376.1288 K on V1 = 123.900 cm^3/mol
    -- p-xylene's -- while naming toluene as both solvents gives 372.3771 K on
    V1 = 106.800 cm^3/mol, a 3.75 K disagreement about the same physical system, and the
    verdict falls from supported to inconclusive.
  * M4, inflating the enthalpic part of chi by 1.05 -> `the_binary_solvent_mixing_rule_
    reduces_to_each_pure_solvent_chi` fails (the endpoint chi no longer returns the declared
    one at 298.15 K) and the boundary moves +0.31 K. Caught before and still caught.
  * M5, inflating the Flory slope k by 1 % -> `the_dilute_limit_reproduces_van_t_hoff_
    cryoscopy` AND `the_flory_plot_inversion_recovers_the_published_heat_of_fusion` both
    fail, boundary -0.26 K. Caught before and still caught.
  * M6, dropping the (1 - f_H) split in chi(T) -> the same endpoint gate fails and the
    boundary moves +7.98 K. Caught before and still caught.
  * M7, dropping rho_c from dH_v = dH_u rho_c / M_u in the Gibbs-Thomson term. EXACTLY ZERO
    change on the shipped defaults, because HDPE's rho_c is 1.000: THE REFERENCE CASE IS
    STRUCTURALLY INCAPABLE OF TESTING THAT FACTOR and no tightening of a tolerance would
    change that. On PVDF/NMP it moves the boundary -6.91 K (412.275 -> 405.369 K). SURVIVED
    before, UNDISCLOSED. NOW CAUGHT on any polymer whose rho_c is not 1 by the same
    independent Gibbs-Thomson leg, which re-enters rho_c and M_u itself: on PVDF/NMP the
    run's Tm_c 464.5353 K meets 473.6270 K from both independent routes, a residual of
    9.09 K against a bar of 4.83e-07 K, and the verdict falls from supported to
    inconclusive. ON HDPE THE MUTATION IS NOT A MUTATION -- the boundary comes back
    373.61265799331227 K, bit for bit the unmutated value, and every gate rightly passes --
    so the gate's own detail line names rho_c on every run and says out loud when the row
    carries 1.000 and therefore cannot test it.

WHAT IS STILL NOT GATED, AND WHAT A PLAUSIBLE ERROR IN IT IS WORTH
-----------------------------------------------------------------
The Gibbs-Thomson leg above is a REDUNDANT INDEPENDENT IMPLEMENTATION of the same
linearised equation: it constrains sign, factors and arithmetic, and it constrains nothing
about the physics of the input it is given. Two things therefore remain unconstrained by any
gate in this engine, and there is no independent route here that would close either:

  * sigma_e, the basal fold surface energy. It is a shelf constant marked "approximate" on
    six of the ten rows and it enters Tm_c linearly. On the defaults the whole Gibbs-Thomson
    depression is 12.73 K, so a 30 % error in sigma_e -- which is the honest spread of
    published fold surface energies -- is 3.8 K in Tm_c and very nearly 3.8 K in the
    reported boundary, twice the published 1.80 K half-width. NO GATE CONSTRAINS IT. The
    same arithmetic applies to the declared lamella thickness, which enters as 1/l.
  * the linearised Gibbs-Thomson form itself, Tm_c = Tm0 (1 - 2 sigma_e/(dH_v l)). Nothing
    here confronts it with a measured thickness-resolved melting point, so the 12.73 K it
    contributes on the defaults is as good as the equation and the two constants, and no
    gate in this file is evidence about either.

Both are named again in the registry fragment's `exclusions`, in the same words, because
that is the text a caller reads without opening this file.

AND THE GAP THIS ENGINE DOES NOT CLOSE
--------------------------------------
There is NO confrontation here with a published, measured (Tm, phi1) depression pair for a
real polymer/solvent system. The scoping asked for one and it is not in this record, because
no such pair could be verified to the precision this lane's gates are written at, and a
citation quoted from memory to three figures is the same defect as an assumed error bar
wearing a reference's clothes. What the reference gates do confront are the handbook
equilibrium melting points and heats of fusion on the shelf, the exact classical cryoscopic
limit, the mixing rule's endpoints, the two exact crystallinity limits, the pure-solvent
invariance of the mixing rules, and an independently written Gibbs-Thomson solve. Every one
of those is either a limit of this engine's own equations or a shelf constant it was handed;
the one number that is a second OPINION rather than a limit is the Hansen regular-solution
chi, and it is a two-parameter correlation, not a measurement. Closing the gap means one row
of measured (polymer, solvent, phi1, Tm) data, and the gate it feeds is a ten-line addition
to this file.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                                                        # noqa: E402

from _wire import (emit, gate, guard_main, not_established, read_params,   # noqa: E402
                   reference_gate, refinement_uncertainty, widen_to)

R_GAS = 8.314462618           # J/(mol K), CODATA 2018 exact
T_REF_K = 298.15              # the temperature every declared chi is declared AT

# --------------------------------------------------------------------------- the shelf
#
# Handbook thermodynamics of the crystal, per mole of repeat unit. `Vu_cm3_per_mol` is the
# AMORPHOUS molar volume of the repeat unit, because the mixing happens in the amorphous
# phase; `rho_c_g_per_cm3` is the CRYSTAL density and is used only for the Gibbs-Thomson
# volumetric enthalpy. Values are standard polymer-handbook ones (Wunderlich's ATHAS heats
# of fusion, Van Krevelen's densities, Hansen's parameter tables); NOTHING HERE WAS
# RE-DERIVED BY THIS LANE, and `provenance` says how firm each row is. Treat a row marked
# "approximate" as a screening prior, which is the same posture `_polymer_library.py` takes
# about its 250 rows.
#
# Every number a gate confronts comes from this table, so widening it widens what the
# engine can be asked and what it can be checked against.
POLYMERS: dict[int, dict] = {
    0: {"name": "polyethylene (linear)", "abbrev": "HDPE",
        "Tm0_K": 414.6, "dH_u_J_per_mol": 4110.0, "M_u_g_per_mol": 14.027,
        "Vu_cm3_per_mol": 16.41, "rho_c_g_per_cm3": 1.000,
        "sigma_e_mJ_per_m2": 90.0, "delta_d": 17.6, "delta_p": 0.0, "delta_h": 0.0,
        "provenance": "firm: Tm0 414.6 K and dH_u 4110 J/mol (293 J/g x 14.027) are the "
                      "standard equilibrium values for linear PE"},
    1: {"name": "isotactic polypropylene", "abbrev": "iPP",
        "Tm0_K": 460.7, "dH_u_J_per_mol": 8700.0, "M_u_g_per_mol": 42.081,
        "Vu_cm3_per_mol": 49.5, "rho_c_g_per_cm3": 0.936,
        "sigma_e_mJ_per_m2": 100.0, "delta_d": 18.0, "delta_p": 0.0, "delta_h": 1.0,
        "provenance": "firm on Tm0 and dH_u (207 J/g); sigma_e approximate"},
    2: {"name": "poly(vinylidene fluoride)", "abbrev": "PVDF",
        "Tm0_K": 483.0, "dH_u_J_per_mol": 6700.0, "M_u_g_per_mol": 64.034,
        "Vu_cm3_per_mol": 38.1, "rho_c_g_per_cm3": 1.970,
        "sigma_e_mJ_per_m2": 30.0, "delta_d": 17.2, "delta_p": 12.5, "delta_h": 9.2,
        "provenance": "Tm0 is the alpha-phase EQUILIBRIUM value (~210 C), not the ~172 C "
                      "a DSC scan shows; dH_u from 104.6 J/g"},
    3: {"name": "poly(ethylene oxide)", "abbrev": "PEO",
        "Tm0_K": 342.0, "dH_u_J_per_mol": 8660.0, "M_u_g_per_mol": 44.053,
        "Vu_cm3_per_mol": 39.0, "rho_c_g_per_cm3": 1.239,
        "sigma_e_mJ_per_m2": 40.0, "delta_d": 17.3, "delta_p": 3.0, "delta_h": 9.4,
        "provenance": "firm on Tm0 and dH_u (196.8 J/g); PEO/water has an LCST this model "
                      "does not contain, so that pair is a bad use of this engine"},
    4: {"name": "poly(ethylene terephthalate)", "abbrev": "PET",
        "Tm0_K": 553.0, "dH_u_J_per_mol": 26900.0, "M_u_g_per_mol": 192.17,
        "Vu_cm3_per_mol": 144.0, "rho_c_g_per_cm3": 1.455,
        "sigma_e_mJ_per_m2": 60.0, "delta_d": 18.2, "delta_p": 6.4, "delta_h": 6.6,
        "provenance": "firm on Tm0 and dH_u (140 J/g); sigma_e approximate"},
    5: {"name": "polyamide-6", "abbrev": "PA6",
        "Tm0_K": 533.0, "dH_u_J_per_mol": 26000.0, "M_u_g_per_mol": 113.16,
        "Vu_cm3_per_mol": 98.0, "rho_c_g_per_cm3": 1.230,
        "sigma_e_mJ_per_m2": 65.0, "delta_d": 17.0, "delta_p": 3.4, "delta_h": 10.6,
        "provenance": "approximate: published dH_u for PA6 spans 190-241 J/g depending on "
                      "which crystal form the sample held"},
    6: {"name": "poly(L-lactic acid)", "abbrev": "PLLA",
        "Tm0_K": 480.0, "dH_u_J_per_mol": 6700.0, "M_u_g_per_mol": 72.063,
        "Vu_cm3_per_mol": 58.6, "rho_c_g_per_cm3": 1.290,
        "sigma_e_mJ_per_m2": 45.0, "delta_d": 18.6, "delta_p": 9.9, "delta_h": 6.0,
        "provenance": "approximate: the equilibrium Tm0 of PLLA is reported from 480 to "
                      "492 K and dH_u from 91 to 94 J/g"},
    7: {"name": "isotactic polystyrene", "abbrev": "iPS",
        "Tm0_K": 515.0, "dH_u_J_per_mol": 8370.0, "M_u_g_per_mol": 104.15,
        "Vu_cm3_per_mol": 98.9, "rho_c_g_per_cm3": 1.126,
        "sigma_e_mJ_per_m2": 45.0, "delta_d": 18.5, "delta_p": 4.5, "delta_h": 2.9,
        "provenance": "firm on Tm0 and dH_u (~8.4 kJ/mol); sigma_e approximate"},
    8: {"name": "poly(tetrafluoroethylene)", "abbrev": "PTFE",
        "Tm0_K": 605.0, "dH_u_J_per_mol": 4100.0, "M_u_g_per_mol": 100.02,
        "Vu_cm3_per_mol": 48.5, "rho_c_g_per_cm3": 2.302,
        "sigma_e_mJ_per_m2": 35.0, "delta_d": 16.2, "delta_p": 1.8, "delta_h": 3.4,
        "provenance": "firm on Tm0 and dH_u (41 J/g); PTFE dissolves in nothing below its "
                      "melting point, which is a result this engine should REPRODUCE "
                      "rather than a row to be used casually"},
    9: {"name": "poly(vinyl alcohol)", "abbrev": "PVA",
        "Tm0_K": 523.0, "dH_u_J_per_mol": 7100.0, "M_u_g_per_mol": 44.053,
        "Vu_cm3_per_mol": 34.4, "rho_c_g_per_cm3": 1.350,
        "sigma_e_mJ_per_m2": 50.0, "delta_d": 17.0, "delta_p": 9.0, "delta_h": 18.0,
        "provenance": "approximate: PVA decomposes near its equilibrium Tm0, so that Tm0 "
                      "is an extrapolation and not an observed melting point"},
}

#: Molar volume at 298 K and the three Hansen parameters, in MPa^0.5.
SOLVENTS: dict[int, dict] = {
    0:  {"name": "toluene",                 "V_cm3_per_mol": 106.8, "delta_d": 18.0, "delta_p": 1.4,  "delta_h": 2.0},
    1:  {"name": "water",                   "V_cm3_per_mol": 18.07, "delta_d": 15.5, "delta_p": 16.0, "delta_h": 42.3},
    2:  {"name": "N,N-dimethylformamide",   "V_cm3_per_mol": 77.0,  "delta_d": 17.4, "delta_p": 13.7, "delta_h": 11.3},
    3:  {"name": "N-methyl-2-pyrrolidone",  "V_cm3_per_mol": 96.5,  "delta_d": 18.0, "delta_p": 12.3, "delta_h": 7.2},
    4:  {"name": "acetone",                 "V_cm3_per_mol": 74.0,  "delta_d": 15.5, "delta_p": 10.4, "delta_h": 7.0},
    5:  {"name": "tetrahydrofuran",         "V_cm3_per_mol": 81.7,  "delta_d": 16.8, "delta_p": 5.7,  "delta_h": 8.0},
    6:  {"name": "p-xylene",                "V_cm3_per_mol": 123.9, "delta_d": 17.6, "delta_p": 1.0,  "delta_h": 3.1},
    7:  {"name": "chloroform",              "V_cm3_per_mol": 80.7,  "delta_d": 17.8, "delta_p": 3.1,  "delta_h": 5.7},
    8:  {"name": "dimethyl sulfoxide",      "V_cm3_per_mol": 71.3,  "delta_d": 18.4, "delta_p": 16.4, "delta_h": 10.2},
    9:  {"name": "ethanol",                 "V_cm3_per_mol": 58.6,  "delta_d": 15.8, "delta_p": 8.8,  "delta_h": 19.4},
    10: {"name": "n-hexane",                "V_cm3_per_mol": 131.6, "delta_d": 14.9, "delta_p": 0.0,  "delta_h": 0.0},
    11: {"name": "1,4-dioxane",             "V_cm3_per_mol": 85.7,  "delta_d": 19.0, "delta_p": 1.8,  "delta_h": 7.4},
    12: {"name": "decalin",                 "V_cm3_per_mol": 154.4, "delta_d": 18.0, "delta_p": 0.0,  "delta_h": 0.0},
    13: {"name": "dichloromethane",         "V_cm3_per_mol": 63.9,  "delta_d": 17.0, "delta_p": 7.3,  "delta_h": 7.1},
    14: {"name": "cyclohexanone",           "V_cm3_per_mol": 104.0, "delta_d": 17.8, "delta_p": 6.3,  "delta_h": 5.1},
    15: {"name": "1,2-dichlorobenzene",     "V_cm3_per_mol": 112.8, "delta_d": 19.2, "delta_p": 6.3,  "delta_h": 3.3},
}

#: Pairs with a KNOWN liquid-liquid miscibility gap at ambient conditions, keyed by the
#: sorted code pair. The value is (upper edge of the low branch, lower edge of the high
#: branch) in volume fraction of the LOWER-CODE solvent, so the single-phase region is
#: [0, lo] union [hi, 1] and everything strictly between the two is two liquid phases in
#: which "the solvent composition" is not a defined quantity at all. Numbers are mutual
#: solubilities converted to volume fraction from handbook mass solubilities and are
#: deliberately coarse -- one significant figure decides these gates, not three.
#:
#: Only pairs this engine is confident about are listed, and they are all water plus a
#: non-polar organic. A pair that is NOT listed is treated as fully miscible and the record
#: says so in `miscibility_shelf_hit`, because a warning that fires on most clean runs is
#: not a signal (nine dismissals train the tenth).
MISCIBILITY_GAPS: dict[tuple[int, int], tuple[float, float]] = {
    (0, 1):  (0.0006,   0.9995),      # toluene / water
    (1, 6):  (0.0002,   0.99985),     # water / p-xylene
    (1, 7):  (0.0012,   0.9946),      # water / chloroform
    (1, 10): (0.001,    0.999987),    # water / n-hexane
    (1, 12): (1e-6,     0.999999),    # water / decalin
    (1, 13): (0.0026,   0.990),       # water / dichloromethane
    (1, 14): (0.08,     0.976),       # water / cyclohexanone
    (1, 15): (0.0001,   0.9999),      # water / 1,2-dichlorobenzene
}

ENGINE_VERSION = ("from-scratch Flory-Huggins with Flory melting-point-depression and a "
                  "Gibbs-Thomson lamellar term; the boundary is solved in CLOSED FORM and "
                  "confronted with an own-written bisection ladder and with "
                  "scipy.optimize.brentq. No thermodynamic, activity-coefficient or "
                  "COSMO-RS library is imported anywhere in this engine")

#: Volume fractions of diluent at which the Flory-plot inversion is performed. The Flory
#: plot is (1/Tm - 1/Tm_c)/phi1 against phi1, whose intercept is R Vu/(dH_u V1) and whose
#: slope is -chi times that; the inversion is how the heat of fusion and chi are MEASURED
#: from a depression curve in the literature, so running it backwards through this engine
#: is a confrontation with the published dH_u rather than a self-check.
FLORY_PLOT_PHI1 = np.linspace(0.02, 0.20, 10)

#: Amorphous-phase diluent fraction of the cryoscopic probe. Small enough that the van 't
#: Hoff limit is approached to one part in 1e6 and large enough that the difference is far
#: above double-rounding noise.
VAN_T_HOFF_PROBE_PHI1 = 1.0e-5


def _hansen_distance_squared(a: dict, b: dict) -> float:
    """Hansen's quadratic form, in MPa. The 4x weight on the dispersion axis is Hansen's."""
    return ((a["delta_d"] - b["delta_d"]) ** 2
            + 0.25 * (a["delta_p"] - b["delta_p"]) ** 2
            + 0.25 * (a["delta_h"] - b["delta_h"]) ** 2)


def _bisect(f, lo: float, hi: float, iterations: int) -> float:
    """Own-written bisection, `iterations` halvings, no early exit.

    No early exit on purpose: this is the rung of a TOLERANCE LADDER, and a solver that
    stops when it is happy does not have a declared tolerance. `iterations` halvings of the
    declared bracket leave a residual bracket of (hi - lo) / 2**iterations, which is what
    the ladder measures.
    """
    f_lo, f_hi = f(lo), f(hi)
    if f_lo == 0.0:
        return lo
    if f_hi == 0.0:
        return hi
    if (f_lo > 0.0) == (f_hi > 0.0):
        raise ValueError(f"the bracket [{lo:g}, {hi:g}] does not change sign")
    for _ in range(int(iterations)):
        mid = 0.5 * (lo + hi)
        f_mid = f(mid)
        if f_mid == 0.0:
            return mid
        if (f_mid > 0.0) == (f_lo > 0.0):
            lo, f_lo = mid, f_mid
        else:
            hi, f_hi = mid, f_mid
    return 0.5 * (lo + hi)


def _refuse(gates: list, note: str, diagnostics: dict | None = None) -> None:
    """A refusal is an ordinary successful answer carrying a named gate, not an error."""
    payload = {"solver_invoked": False, "refusal": note}
    payload.update(diagnostics or {})
    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {"name": "dissolution_boundary_temperature_K", "value": None,
                       "unit": "K",
                       "uncertainty": not_established(
                           "the boundary was not solved, so there is nothing to bound")},
        "gates": gates,
        "diagnostics": payload,
    })


def body() -> None:                                    # noqa: C901 - one linear recipe
    p = read_params()

    poly_code = int(round(p["polymer_code"]))
    a_code = int(round(p["solvent_a_code"]))
    b_code = int(round(p["solvent_b_code"]))
    psi_a = float(p["solvent_a_volume_fraction"])
    phi2 = float(p["polymer_volume_fraction"])
    x_c = float(p["crystallinity"])
    lamella_nm = float(p["lamella_thickness_nm"])
    sigma_declared = float(p["fold_surface_energy_mJ_per_m2"])
    chi_a_ref = float(p["chi_polymer_solvent_a"])
    chi_b_ref = float(p["chi_polymer_solvent_b"])
    chi_ab = float(p["chi_solvent_a_solvent_b"])
    f_h = float(p["chi_enthalpic_fraction"])
    d_chi = float(p["chi_uncertainty"])
    dp_n = float(p["degree_of_polymerization"])
    t_lo = float(p["temperature_search_low_K"])
    t_hi = float(p["temperature_search_high_K"])
    chi_s0 = float(p["hansen_entropic_chi"])
    hansen_prefactor = float(p["hansen_prefactor"])
    spread_tol_K = float(p["chi_model_spread_tolerance_K"])
    vh_tol = float(p["van_t_hoff_relative_tolerance"])
    dh_tol = float(p["heat_of_fusion_recovery_relative_tolerance"])
    chi_rec_tol = float(p["chi_recovery_tolerance"])
    exact_tol_K = float(p["exact_root_agreement_K"])
    n_bisect = int(round(p["bisection_iterations"]))

    envelope: list = []

    # ------------------------------------------------------------------ the shelf lookup
    on_shelf = poly_code in POLYMERS
    envelope.append(gate(
        "the_polymer_is_on_the_shelf", "envelope", on_shelf,
        (f"polymer_code {poly_code} -> {POLYMERS[poly_code]['name']} "
         f"({POLYMERS[poly_code]['abbrev']}); provenance: "
         f"{POLYMERS[poly_code]['provenance']}") if on_shelf else
        (f"polymer_code {poly_code} is not on the shelf, which carries "
         f"{len(POLYMERS)} semi-crystalline polymers with codes "
         f"{min(POLYMERS)}..{max(POLYMERS)}. This engine needs an equilibrium melting "
         f"point, a heat of fusion per repeat unit and a repeat-unit molar volume, and it "
         f"will not invent any of them")))
    if not on_shelf:
        _refuse(envelope, f"no polymer with code {poly_code}")
        return

    solvents_on_shelf = a_code in SOLVENTS and b_code in SOLVENTS
    envelope.append(gate(
        "the_solvents_are_on_the_shelf", "envelope", solvents_on_shelf,
        (f"solvent A {a_code} -> {SOLVENTS[a_code]['name']}, solvent B {b_code} -> "
         f"{SOLVENTS[b_code]['name']}") if solvents_on_shelf else
        (f"solvent codes ({a_code}, {b_code}) are not both on the {len(SOLVENTS)}-solvent "
         f"shelf (codes {min(SOLVENTS)}..{max(SOLVENTS)})")))
    if not solvents_on_shelf:
        _refuse(envelope, f"no solvent pair with codes ({a_code}, {b_code})")
        return

    poly = POLYMERS[poly_code]
    sol_a, sol_b = SOLVENTS[a_code], SOLVENTS[b_code]
    psi_b = 1.0 - psi_a

    # ------------------------------------------------------------------ envelope gates
    #
    # (1) Crystallinity is a volume fraction of the polymer. The HARD bound in the registry
    # is deliberately wider than [0, 1] so that this gate is reachable and testable -- the
    # same reason `nafion_water_diffusion` allows seed_count = 1. The physical refusal
    # lives here, where it can be read in the record, rather than in a bound that refuses
    # before dispatch and says only "outside the hard domain".
    crystallinity_ok = 0.0 <= x_c <= 1.0
    envelope.append(gate(
        "the_crystallinity_is_a_physical_volume_fraction", "envelope", crystallinity_ok,
        f"crystallinity {x_c:g} of the polymer volume"
        + ("" if crystallinity_ok else
           ". A degree of crystallinity is a volume fraction of the polymer phase and "
           "cannot be negative or above one. Outside [0, 1] the amorphous-phase "
           "enrichment phi1_eff = phi1 / (phi1 + (1 - Xc) phi2) is not a composition "
           "either -- above one it is larger than unity, below zero it inverts -- so there "
           "is no mixture to write a Flory-Huggins free energy for")))
    if not crystallinity_ok:
        _refuse(envelope, "crystallinity is outside [0, 1]")
        return

    interior = 0.0 < phi2 < 1.0
    envelope.append(gate(
        "the_polymer_volume_fraction_is_an_interior_fraction", "envelope", interior,
        f"polymer volume fraction {phi2:g}"
        + ("" if interior else
           ". At 0 there is no polymer to dissolve and at 1 there is no solvent, so "
           "neither endpoint is a dissolution problem. The zero-diluent LIMIT is still "
           "checked, analytically, by the reference gate below")))
    if not interior:
        _refuse(envelope, "the polymer volume fraction is not strictly inside (0, 1)")
        return

    ordered = 0.0 < t_lo < t_hi
    envelope.append(gate(
        "the_temperature_search_range_is_ordered", "envelope", ordered,
        f"declared search range [{t_lo:g}, {t_hi:g}] K. The boundary is reported only if "
        f"it falls inside it; this engine does not extrapolate past a range the caller "
        f"declared"))
    if not ordered:
        _refuse(envelope, "the declared temperature search range is empty or inverted")
        return

    # (2) The solvent pair's own miscibility window. A composition inside a liquid-liquid
    # gap is not a composition: there are two solvent phases with two different
    # compositions and a single chi_mix does not describe either of them.
    key = (min(a_code, b_code), max(a_code, b_code))
    gap = MISCIBILITY_GAPS.get(key)
    shelf_hit = gap is not None
    if a_code == b_code:
        shelf_hit, gap = False, None
    if gap is None:
        window_ok = 0.0 <= psi_a <= 1.0
        window_note = ("this pair is not on the miscibility-gap shelf, so it is treated as "
                       "fully miscible over the whole composition range")
    else:
        # The shelf is keyed on the LOWER code; translate to psi_a.
        lo_edge, hi_edge = gap
        psi_lower = psi_a if a_code < b_code else psi_b
        window_ok = (psi_lower <= lo_edge) or (psi_lower >= hi_edge)
        window_note = (
            f"{SOLVENTS[key[0]]['name']} / {SOLVENTS[key[1]]['name']} has a "
            f"liquid-liquid miscibility gap: single phase only for a "
            f"{SOLVENTS[key[0]]['name']} volume fraction in [0, {lo_edge:g}] or "
            f"[{hi_edge:g}, 1], and the request sits at {psi_lower:g}")
    envelope.append(gate(
        "the_solvent_composition_is_inside_the_pairs_miscibility_window", "envelope",
        window_ok,
        f"solvent A ({sol_a['name']}) volume fraction {psi_a:g}; {window_note}"
        + ("" if window_ok else
           ". Inside the gap the solvent is TWO liquid phases with two different "
           "compositions, so there is no single mixed-solvent molar volume and no single "
           "chi_mix; the polymer would partition between them and this engine models one "
           "homogeneous diluent. Refused rather than averaged")))
    if not window_ok:
        _refuse(envelope, "the solvent composition lies inside the pair's liquid-liquid "
                          "miscibility gap",
                {"miscibility_shelf_hit": shelf_hit,
                 "miscibility_gap": list(gap) if gap else None})
        return

    # ------------------------------------------------------------- the model, assembled
    #
    # Ideal volume additivity for the mixed diluent, and a volume-fraction average for the
    # Hansen parameters. Both are the standard mixing rules; neither is exact and both are
    # named in the exclusions.
    def mixed_diluent(pa: float | None = None,
                      sol_second: dict | None = None) -> tuple[float, dict]:
        """Molar volume and Hansen parameters of the binary diluent, as a FUNCTION.

        `pa` overrides the run's solvent composition and `sol_second` overrides which row
        is solvent B, because the pure-solvent invariance gate below has to re-assemble the
        diluent through the same three lines the run used. An independent review found the
        mixing rule's psi weights unconstrained by any gate: swapping them
        (`pb * V_A + pa * V_B`) moved the default boundary 1.49 K and 3.75 K at psi_a = 1,
        where the run is 100 % solvent A while V1 is solvent B's molar volume, with every
        gate green. The endpoint chi gate could not see it because it probes chi_mix only.
        A probe that re-writes these lines inline would test a copy of them, which is the
        defect `chi_mix_coefficients` already carries a comment about.
        """
        pa = psi_a if pa is None else float(pa)
        sec = sol_b if sol_second is None else sol_second
        pb = 1.0 - pa
        v1 = pa * sol_a["V_cm3_per_mol"] + pb * sec["V_cm3_per_mol"]
        hansen = {axis: pa * sol_a[axis] + pb * sec[axis]
                  for axis in ("delta_d", "delta_p", "delta_h")}
        return v1, hansen

    v1_mix, mixed_solvent = mixed_diluent()

    # chi_mix(T) = c0 + c1/T. The single-liquid (Scott) mixing rule
    #     chi_mix = psi_a chi_PA + psi_b chi_PB - psi_a psi_b chi_AB
    # reduces to chi_PA at psi_a = 1 and to chi_PB at psi_a = 0 identically, which is what
    # the endpoint reference gate checks to machine precision. The -psi_a psi_b chi_AB term
    # is the co-solvency / anti-solvency term: two non-solvents whose MIXTURE dissolves the
    # polymer is exactly the case a purely linear rule cannot produce.
    def chi_mix_coefficients(chi_a: float, chi_b: float,
                             pa: float | None = None,
                             chi_ab_over: float | None = None) -> tuple[float, float]:
        """`pa` overrides the run's own solvent composition.

        The endpoint reference gate below calls THIS function at pa = 1 and pa = 0. An
        earlier version of that gate re-wrote the three lines inline, and a probe that
        replaced `- psi_a psi_b chi_AB` with `- chi_AB - 0.01` here left every gate passing
        while moving the published boundary by 0.39 K: the gate was testing a copy of the
        rule and not the rule the run used. Nothing else in this engine would have seen it.
        """
        pa = psi_a if pa is None else float(pa)
        pb = 1.0 - pa
        cross = chi_ab if chi_ab_over is None else float(chi_ab_over)
        x = pa * chi_a + pb * chi_b
        return (x * (1.0 - f_h) - pa * pb * cross, x * f_h * T_REF_K)

    c0, c1 = chi_mix_coefficients(chi_a_ref, chi_b_ref)

    def chi_mix(T: float, coeffs=None) -> float:
        k0, k1 = coeffs if coeffs is not None else (c0, c1)
        return k0 + k1 / T

    # The crystal the diluent has to melt is a finite lamella, so its own melting point is
    # below the equilibrium Tm0 by the Gibbs-Thomson term. dH_v = dH_u rho_c / M_u.
    dh_v_J_per_m3 = poly["dH_u_J_per_mol"] * poly["rho_c_g_per_cm3"] / poly["M_u_g_per_mol"] * 1e6
    sigma_e = (sigma_declared if sigma_declared > 0.0 else poly["sigma_e_mJ_per_m2"]) * 1e-3
    gibbs_thomson = 2.0 * sigma_e / (dh_v_J_per_m3 * lamella_nm * 1e-9)
    tm_c = poly["Tm0_K"] * (1.0 - gibbs_thomson)
    lamella_ok = tm_c > 1.0
    envelope.append(gate(
        "the_lamellar_melting_point_is_above_absolute_zero", "envelope", lamella_ok,
        f"Gibbs-Thomson depression 2 sigma_e / (dH_v l) = {gibbs_thomson:.6g} of Tm0 = "
        f"{poly['Tm0_K']:g} K, giving a lamellar melting point {tm_c:.4f} K for a "
        f"{lamella_nm:g} nm lamella with sigma_e = {1e3 * sigma_e:g} mJ/m^2 and dH_v = "
        f"{dh_v_J_per_m3 / 1e6:.4g} J/cm^3"
        + ("" if lamella_ok else
           ". A Gibbs-Thomson term at or above unity means the declared lamella is thinner "
           "than the critical nucleus for this polymer, so there is no crystal to melt and "
           "no dissolution boundary to report. Linearised Gibbs-Thomson is not valid there "
           "either")))
    if not lamella_ok:
        _refuse(envelope, "the Gibbs-Thomson term drives the lamellar melting point to or "
                          "below absolute zero",
                {"gibbs_thomson_fraction": gibbs_thomson})
        return

    # The crystal is impenetrable, so the diluent mixes only with the amorphous fraction and
    # the LOCAL composition the Flory-Huggins chemical potential sees is enriched in it.
    phi1 = 1.0 - phi2

    def amorphous_diluent_fraction(xc: float | None = None) -> float:
        """phi1_eff = phi1 / (phi1 + (1 - Xc) phi2), as a FUNCTION of the crystallinity.

        The crystallinity-limit gate below calls this at Xc = 0, at Xc = 1 and along a
        scan, for the reason the same review found: writing `Xc * phi2` in place of
        `(1 - Xc) * phi2` -- the crystallinity entering the amorphous enrichment the wrong
        way round -- moved the default boundary only 0.12 K and 3.90 K at Xc = 0.9,
        phi2 = 0.30, and no gate in this engine saw it. The two limits it violates are
        exact, so the probes have to go through this function and not a copy of it.
        """
        xc = x_c if xc is None else float(xc)
        return phi1 / (phi1 + (1.0 - xc) * phi2)

    phi1_eff = amorphous_diluent_fraction()

    # k = R Vu / (dH_u V1): the Flory slope, 1/K. Vu and V1 are both cm^3/mol so the ratio
    # is dimensionless and no unit conversion enters.
    def flory_slope(v1: float) -> float:
        return R_GAS * poly["Vu_cm3_per_mol"] / (poly["dH_u_J_per_mol"] * float(v1))

    k_flory = flory_slope(v1_mix)

    def boundary_closed_form(coeffs, phi: float, tmc: float,
                             k: float | None = None) -> float:
        """Exact solution of 1/T - 1/Tm_c = k (phi - chi(T) phi^2) for chi(T) = c0 + c1/T.

        Both the 1/T of the melting criterion and the 1/T of the enthalpic part of chi are
        linear in 1/T, so the criterion is linear in 1/T and the boundary is algebraic.
        Returns NaN where the denominator is non-positive, which is the case in which no
        positive temperature satisfies the criterion at all.
        """
        k0, k1 = coeffs
        k = k_flory if k is None else float(k)
        num = 1.0 + k * phi * phi * k1
        den = 1.0 / tmc + k * phi - k * phi * phi * k0
        if den <= 0.0 or num <= 0.0:
            return float("nan")
        return num / den

    t_exact = boundary_closed_form((c0, c1), phi1_eff, tm_c)

    exists = math.isfinite(t_exact) and t_lo <= t_exact <= t_hi
    envelope.append(gate(
        "a_dissolution_boundary_exists_inside_the_declared_temperature_range", "envelope",
        exists,
        (f"the melting criterion 1/T - 1/Tm_c = k (phi1_eff - chi(T) phi1_eff^2) with "
         f"k = {k_flory:.6g} 1/K, phi1_eff = {phi1_eff:.6f} and chi_mix(T) = {c0:.6g} + "
         f"{c1:.6g}/T " )
        + (f"is satisfied at {t_exact:.4f} K, inside [{t_lo:g}, {t_hi:g}] K" if exists else
           (f"has no solution at any positive temperature: the coefficient of 1/T is "
            f"positive while the constant term is too, so 1/T would have to be negative. "
            f"chi_mix is large enough that mixing costs more free energy than melting the "
            f"crystal releases at every temperature -- this polymer does not dissolve in "
            f"this solvent, at this composition, ever. Reported as a refusal and NOT "
            f"extrapolated"
            if not math.isfinite(t_exact) else
            f"is satisfied at {t_exact:.4f} K, which is outside the declared search range "
            f"[{t_lo:g}, {t_hi:g}] K. Widen the range if that temperature is one the "
            f"experiment can reach; this engine will not report a boundary the caller "
            f"declared out of bounds"))))
    if not exists:
        _refuse(envelope, "no dissolution boundary exists inside the declared temperature "
                          "range",
                {"closed_form_boundary_temperature_K": (t_exact if math.isfinite(t_exact)
                                                        else None),
                 "amorphous_phase_solvent_volume_fraction": phi1_eff,
                 "lamellar_crystal_melting_point_K": tm_c,
                 "chi_mix_coefficients": {"constant": c0, "over_T": c1},
                 "flory_slope_per_K": k_flory})
        return

    # ------------------------------------------- the numerical confrontation of that root
    #
    # The observable IS the closed form. The bisection ladder and brentq are here to catch
    # the case where the algebra above and the criterion it claims to solve have drifted
    # apart -- a sign slip in the chi phi^2 term, a wrong k, a mis-assembled phi1_eff --
    # which is invisible in a closed form that is simply evaluated.
    def criterion(T: float) -> float:
        return (1.0 / T - 1.0 / tm_c
                - k_flory * (phi1_eff - chi_mix(T) * phi1_eff ** 2))

    rungs = sorted({max(6, n_bisect // 4), max(8, n_bisect // 2), max(10, n_bisect)})
    ladder, ladder_labels = [], []
    for n in rungs:
        ladder.append(float(_bisect(criterion, t_lo, t_hi, n)))
        ladder_labels.append(f"{n} bisection halvings of [{t_lo:g}, {t_hi:g}] K")
    t_bisect = ladder[-1]

    from scipy.optimize import brentq                                      # noqa: E402
    t_brentq = float(brentq(criterion, t_lo, t_hi, xtol=1e-12, rtol=8.9e-16))

    ladder_unc = refinement_uncertainty(ladder, ladder_labels,
                                        "dissolution_boundary_temperature_K",
                                        value=t_exact)

    # ------------------------------------------------------------ the published interval
    #
    # THE CHI IS DECLARED, NOT PREDICTED, AND THAT IS WHAT THE INTERVAL SAYS. Re-solving the
    # boundary at chi_ref +- the declared chi uncertainty is a MEASUREMENT of how much of
    # the answer is the caller's chi; it is two more closed-form solves, not an assumption.
    if d_chi > 0.0:
        t_chi_lo = boundary_closed_form(chi_mix_coefficients(chi_a_ref + d_chi,
                                                            chi_b_ref + d_chi),
                                        phi1_eff, tm_c)
        t_chi_hi = boundary_closed_form(chi_mix_coefficients(chi_a_ref - d_chi,
                                                            chi_b_ref - d_chi),
                                        phi1_eff, tm_c)
    else:
        t_chi_lo = t_chi_hi = float("nan")

    # The independent chi: a regular-solution / Hansen estimate from solubility parameters
    # alone, with no declared chi anywhere in it. chi_H(T) = chi_s0 + a V1 (dDelta)^2/(R T),
    # with V1 in cm^3/mol and (dDelta)^2 in MPa, so V1 (dDelta)^2 is already J/mol.
    hansen_sq = _hansen_distance_squared(poly, mixed_solvent)
    hansen_c0, hansen_c1 = chi_s0, hansen_prefactor * v1_mix * hansen_sq / R_GAS
    t_hansen = boundary_closed_form((hansen_c0, hansen_c1), phi1_eff, tm_c)
    chi_hansen_at_boundary = (chi_mix(t_hansen, (hansen_c0, hansen_c1))
                              if math.isfinite(t_hansen) else float("nan"))
    hansen_spread_K = (abs(t_hansen - t_exact) if math.isfinite(t_hansen)
                       else float("nan"))

    if d_chi > 0.0 and math.isfinite(t_chi_lo) and math.isfinite(t_chi_hi):
        lo, hi = min(t_chi_lo, t_chi_hi), max(t_chi_lo, t_chi_hi)
        unc = {
            "kind": "sensitivity_interval",
            "low": lo, "high": hi,
            "half_width": 0.5 * (hi - lo),
            "relative_half_width": 0.5 * (hi - lo) / abs(t_exact),
            "value_hint": t_exact,
            "ladder": [{"level": f"chi_ref {chi_a_ref - d_chi:+.4g} / "
                                 f"{chi_b_ref - d_chi:+.4g}", "value": t_chi_hi},
                       {"level": f"chi_ref {chi_a_ref:+.4g} / {chi_b_ref:+.4g}",
                        "value": t_exact},
                       {"level": f"chi_ref {chi_a_ref + d_chi:+.4g} / "
                                 f"{chi_b_ref + d_chi:+.4g}", "value": t_chi_lo}],
            "basis": (
                f"The boundary re-solved with BOTH polymer-solvent chi parameters shifted "
                f"coherently by the caller's declared chi uncertainty of {d_chi:g}, which "
                f"is the worst case for a mixed solvent: {t_chi_hi:.4f} K at "
                f"chi - {d_chi:g} and {t_chi_lo:.4f} K at chi + {d_chi:g}, against "
                f"{t_exact:.4f} K at the declared chi. This is a sensitivity to an INPUT "
                f"and is not a confidence interval and not a discretization error. The "
                f"numerics of this engine are exact -- the boundary is algebraic and the "
                f"bisection ladder reproduces it to "
                f"{abs(t_bisect - t_exact):.3g} K -- so a discretization interval here "
                f"would be a number near machine precision published as though it were "
                f"the accuracy of the answer, which is the opposite of the truth. What "
                f"limits this answer is that chi is DECLARED and not predicted, and this "
                f"interval is the size of that. It is then widened onto an INDEPENDENT "
                f"chi: a Hansen regular-solution estimate from solubility parameters "
                f"alone gives {t_hansen:.4f} K, {hansen_spread_K:.4f} K away. "
                f"ladder_low/ladder_high keep the declared-chi band before that widening, "
                f"and both terms are published separately as secondaries so a study can "
                f"rebuild whichever bar it wants without another engine call. The "
                f"`ladder` field holds the three chi legs, not a refinement ladder; this "
                f"engine has no refinement knob to climb."),
        }
        widen_to(unc, t_hansen)
    else:
        unc = not_established(
            f"chi_uncertainty was declared {d_chi:g}, so there is no declared chi "
            f"allowance to propagate, and this engine will not invent one. Its numerics "
            f"are exact (the boundary is algebraic; the bisection ladder reproduces it to "
            f"{abs(t_bisect - t_exact):.3g} K) so there is no discretization interval to "
            f"publish either, and a temperature band copied from a paper or a "
            f"pre-registered floor of a few kelvin is precisely the assumed error bar this "
            f"lane's uncertainty vocabulary exists to forbid. Declare a chi uncertainty "
            f"and the record carries a measured sensitivity_interval. The independent "
            f"Hansen regular-solution boundary is still published as a secondary: it lies "
            f"{hansen_spread_K:.4f} K from the reported value, which is the only "
            f"quantitative statement about this answer's model error that was measured.")

    # ------------------------------------------------------------- the reference legs
    #
    # (a) Zero diluent. phi1_eff = 0 removes the entire mixing term, so the boundary must
    # be the lamellar crystal's own melting point, exactly. This is the limit the original
    # scoping of this engine called "the athermal limit chi = 0", and that is not what
    # Flory's equation says: at chi = 0 the depression is at its MAXIMUM, because the
    # depression term is k(phi1 - chi phi1^2) and chi only ever reduces it. The limit that
    # reduces to the crystalline melting point exactly is zero DILUENT, and that is what is
    # gated here. The chi = 0 case is gated too, as the extremum it actually is.
    t_zero_diluent = boundary_closed_form((c0, c1), 0.0, tm_c)
    zero_diluent_residual = abs(t_zero_diluent - tm_c)

    # (b) Zero diluent AND an infinite lamella: the published equilibrium melting point.
    t_published_limit = boundary_closed_form((c0, c1), 0.0, poly["Tm0_K"])
    published_residual = abs(t_published_limit - poly["Tm0_K"])

    # (c) The classical cryoscopic limit. For phi1_eff -> 0 the Flory criterion linearises
    # to van 't Hoff freezing-point depression with the repeat unit as the solvent:
    # dT = R Tm_c^2 x1 / dH_u, x1 -> (Vu/V1) phi1_eff. Independent closed form, not this
    # engine's algebra rearranged.
    t_probe = boundary_closed_form((0.0, 0.0), VAN_T_HOFF_PROBE_PHI1, tm_c)
    dt_probe = tm_c - t_probe
    dt_van_t_hoff = (R_GAS * tm_c ** 2 * (poly["Vu_cm3_per_mol"] / v1_mix)
                     * VAN_T_HOFF_PROBE_PHI1 / poly["dH_u_J_per_mol"])
    vh_rel = abs(dt_probe - dt_van_t_hoff) / abs(dt_van_t_hoff)

    # (d) The mixing rule's endpoints, at machine precision, in both directions, through
    # the SAME function the run used.
    end_a = psi_a
    endpoint_errors = []
    for psi_probe, expect, label in ((1.0, chi_a_ref, "psi_a = 1 -> chi_polymer_solvent_a"),
                                     (0.0, chi_b_ref, "psi_a = 0 -> chi_polymer_solvent_b")):
        k0, k1 = chi_mix_coefficients(chi_a_ref, chi_b_ref, pa=psi_probe)
        endpoint_errors.append((label, abs(k0 + k1 / T_REF_K - expect)))
    endpoint_worst = max(err for _, err in endpoint_errors)

    # (e) chi = 0 is the LARGEST depression the model can produce at fixed composition,
    # because the depression term is k(phi1 - chi phi1^2) and is monotone decreasing in chi.
    # A sign slip on the chi phi1^2 term inverts that and this is the gate that sees it.
    t_athermal = boundary_closed_form((0.0, 0.0), phi1_eff, tm_c)

    # (f) The Flory-plot inversion: the literature's own route from a measured depression
    # curve to dH_u and chi, run backwards through this engine and confronted with the
    # SHELF's published heat of fusion. IT CONFRONTS k, Vu/V1 AND THE FIT -- NOT Tm_c. The
    # plot's ordinate is (1/Tm - 1/Tm_c)/phi1, so any error in how Tm_c was built divides
    # out of it to first order; a review confirmed by execution that both a flipped
    # Gibbs-Thomson sign and a dropped rho_c pass this leg untouched. Tm_c is gated by the
    # independent Gibbs-Thomson leg (g) below and not here.
    y_plot, ok_plot = [], True
    for phi in FLORY_PLOT_PHI1:
        t_phi = boundary_closed_form((c0, c1), float(phi), tm_c)
        if not math.isfinite(t_phi):
            ok_plot = False
            break
        y_plot.append((1.0 / t_phi - 1.0 / tm_c) / float(phi))
    if ok_plot:
        slope, intercept = np.polyfit(FLORY_PLOT_PHI1, np.asarray(y_plot), 1)
        dh_recovered = (R_GAS * poly["Vu_cm3_per_mol"] / (float(intercept) * v1_mix)
                        if intercept > 0 else float("nan"))
        chi_recovered = (-float(slope) / float(intercept) if intercept > 0
                         else float("nan"))
    else:
        dh_recovered = chi_recovered = float("nan")
    dh_rel = (abs(dh_recovered - poly["dH_u_J_per_mol"]) / poly["dH_u_J_per_mol"]
              if math.isfinite(dh_recovered) else float("nan"))
    # The Flory plot's slope reads chi at the temperature the plot sits at, which is the
    # dilute end of the curve, i.e. near Tm_c -- not at T_REF_K and not at the boundary.
    chi_at_tm_c = chi_mix(tm_c)
    chi_rec_err = (abs(chi_recovered - chi_at_tm_c) if math.isfinite(chi_recovered)
                   else float("nan"))

    # (g) THE LAMELLAR MELTING POINT, RE-DERIVED AND RE-SOLVED. The whole Gibbs-Thomson
    # block was ungated: flipping the sign of the depression moved the default boundary
    # 21.5 K and dropping rho_c from dH_v moved PVDF/NMP 6.9 K, and both PASSED every gate
    # including the Flory-plot inversion, which is blind to Tm_c by construction (it fits
    # (1/Tm - 1/Tm_c)/phi1, so an error in Tm_c divides out to first order).
    #
    # Two legs, neither of which touches `dh_v_J_per_m3`, `gibbs_thomson` or `tm_c`:
    #   1. the depression in KELVIN written straight off the shelf rows, with rho_c and M_u
    #      re-entered here and the sign carried by a subtraction rather than by a factor
    #      (1 - x): dT = 2 sigma_e Tm0 M_u / (dH_u rho_c l).
    #   2. the same balance solved NUMERICALLY instead of algebraically -- bisection on
    #      g(T) = dH_v (1 - T/Tm0) - 2 sigma_e / l, whose root is the lamellar melting
    #      point -- so a mis-arranged algebraic form separates from it.
    #
    # WHAT THIS IS AND IS NOT. It is a redundant independent IMPLEMENTATION of the same
    # linearised Gibbs-Thomson equation, so it constrains sign, factors and arithmetic. It
    # is NOT an independent physical reference: it cannot test sigma_e, the linearisation
    # itself, or whether the shelf's fold surface energy is right, and the exclusions say
    # so with the factor those are worth.
    dh_v_leg = (poly["dH_u_J_per_mol"] / poly["M_u_g_per_mol"]
                * poly["rho_c_g_per_cm3"] * 1e6)                    # J/m^3, re-derived
    dt_gibbs_thomson = (2.0 * sigma_e * poly["Tm0_K"] * poly["M_u_g_per_mol"]
                        / (poly["dH_u_J_per_mol"] * poly["rho_c_g_per_cm3"] * 1e6
                           * lamella_nm * 1e-9))
    tm_c_reference = poly["Tm0_K"] - dt_gibbs_thomson

    def lamellar_balance(T: float) -> float:
        """Bulk melting driving force at T minus the fold-surface penalty of a lamella."""
        return dh_v_leg * (1.0 - T / poly["Tm0_K"]) - 2.0 * sigma_e / (lamella_nm * 1e-9)

    try:
        tm_c_bisected = float(_bisect(lamellar_balance, 1.0e-6, poly["Tm0_K"], 200))
    except ValueError:
        tm_c_bisected = float("nan")
    tm_c_residual_K = max(abs(tm_c - tm_c_reference),
                          (abs(tm_c - tm_c_bisected) if math.isfinite(tm_c_bisected)
                           else float("inf")))

    # (h) PURE-SOLVENT INVARIANCE. Two ways of declaring "the diluent is pure solvent A"
    # must give the identical boundary, and they go down different arithmetic paths through
    # the mixing rules: psi_a = 1 with solvent B still named, against solvent_b_code =
    # solvent_a_code at the run's OWN psi_a (where a solvent has zero chi with itself, so
    # the cross term is overridden to 0 and chi_PB to chi_PA). This is the gate that sees a
    # swapped psi weighting in V1, which the endpoint chi gate cannot.
    def pure_solvent_a_boundary(pa: float, sol_second: dict, chi_second: float,
                                cross: float) -> tuple[float, float]:
        v1_probe, _ = mixed_diluent(pa, sol_second)
        coeffs = chi_mix_coefficients(chi_a_ref, chi_second, pa=pa, chi_ab_over=cross)
        return (boundary_closed_form(coeffs, phi1_eff, tm_c, k=flory_slope(v1_probe)),
                v1_probe)

    t_pure_by_composition, v1_pure_by_composition = pure_solvent_a_boundary(
        1.0, sol_b, chi_b_ref, chi_ab)
    t_pure_by_relabelling, v1_pure_by_relabelling = pure_solvent_a_boundary(
        psi_a, sol_a, chi_a_ref, 0.0)
    pure_invariance_K = (abs(t_pure_by_composition - t_pure_by_relabelling)
                         if (math.isfinite(t_pure_by_composition)
                             and math.isfinite(t_pure_by_relabelling)) else float("inf"))
    pure_invariance_v1 = abs(v1_pure_by_composition - v1_pure_by_relabelling)
    # With one solvent named twice the two routes are the SAME arithmetic and the probe is
    # a tautology, so it is reported not_applicable rather than passed.
    pure_invariance_testable = a_code != b_code

    # (i) THE CRYSTALLINITY LIMITS. phi1_eff must be the bulk diluent fraction at Xc = 0,
    # must be 1 at Xc = 1, and must rise with Xc -- the crystal is impenetrable, so more
    # crystal means a diluent more concentrated in the amorphous phase that is left.
    phi1_eff_at_zero_xc = amorphous_diluent_fraction(0.0)
    phi1_eff_at_full_xc = amorphous_diluent_fraction(1.0)
    xc_scan = [0.0, 0.2, 0.4, 0.6, 0.8, 0.95]
    xc_scan_values = [amorphous_diluent_fraction(v) for v in xc_scan]
    xc_monotone = all(b >= a - 1e-15 for a, b in zip(xc_scan_values, xc_scan_values[1:]))
    xc_limit_error = max(abs(phi1_eff_at_zero_xc - phi1), abs(phi1_eff_at_full_xc - 1.0))

    # ------------------------------------------------------- is the mixture even stable
    #
    # Melting the crystal is necessary and not sufficient: the amorphous mixture the
    # crystal melts INTO has to be a single phase. The Flory-Huggins spinodal for a chain
    # of m solvent-sized segments is chi_s = 0.5 (1/phi1 + 1/(m phi2)); above it the
    # amorphous phase demixes and "dissolved" is the wrong word for what happens.
    m_segments = dp_n * poly["Vu_cm3_per_mol"] / v1_mix
    chi_spinodal = 0.5 * (1.0 / phi1_eff + 1.0 / (m_segments * (1.0 - phi1_eff)))
    chi_at_boundary = chi_mix(t_exact)
    stable = chi_at_boundary < chi_spinodal
    # Where chi has an enthalpic part it falls with temperature, so there is a temperature
    # above which the amorphous phase is stable: chi_mix(T) = chi_s.
    t_demix = (c1 / (chi_spinodal - c0)
               if (c1 > 0.0 and chi_spinodal > c0) else float("nan"))

    # ------------------------------------------------------------------ the gate sheet
    gates = list(envelope)

    gates.append(gate(
        "the_zero_diluent_limit_is_the_lamellar_crystal_melting_point", "numerical",
        zero_diluent_residual <= 1e-9 * tm_c,
        f"at phi1_eff = 0 the mixing term vanishes identically and the closed form returns "
        f"{t_zero_diluent:.12f} K against the lamellar melting point {tm_c:.12f} K, a "
        f"residual of {zero_diluent_residual:.3g} K. This is the limit that reduces to the "
        f"crystalline melting point EXACTLY. The chi = 0 athermal limit does not: the "
        f"Flory depression term is k(phi1 - chi phi1^2) and chi only ever reduces it, so "
        f"chi = 0 is the point of LARGEST depression ({t_athermal:.4f} K here), which is "
        f"gated separately"))

    gates.append(gate(
        "the_zero_diluent_infinite_lamella_limit_is_the_published_melting_point",
        "numerical", published_residual <= 1e-9 * poly["Tm0_K"],
        f"with the diluent and the Gibbs-Thomson term both removed the chain returns "
        f"{t_published_limit:.12f} K against the shelf's published equilibrium melting "
        f"point for {poly['name']}, {poly['Tm0_K']:g} K -- residual "
        f"{published_residual:.3g} K. Provenance of that number: {poly['provenance']}"))

    gates.append(gate(
        "the_lamellar_melting_point_matches_an_independently_written_gibbs_thomson_solve",
        "numerical", tm_c_residual_K <= 1e-9 * poly["Tm0_K"],
        f"the run's Gibbs-Thomson block gives Tm_c = {tm_c:.9f} K. Written again from the "
        f"shelf rows alone as a depression in kelvin, dT = 2 sigma_e Tm0 M_u / "
        f"(dH_u rho_c l) = {dt_gibbs_thomson:.9f} K, it gives {tm_c_reference:.9f} K; "
        f"solved NUMERICALLY instead of algebraically, by bisecting "
        f"g(T) = dH_v (1 - T/Tm0) - 2 sigma_e/l with dH_v = {dh_v_leg / 1e6:.6g} J/cm^3 "
        f"re-derived here, it gives {tm_c_bisected:.9f} K. Worst residual "
        f"{tm_c_residual_K:.3g} K against a bar of {1e-9 * poly['Tm0_K']:.3g} K. Neither "
        f"leg touches the variables the run built Tm_c from, and the sign is carried by a "
        f"subtraction rather than by a factor (1 - x), so a flipped Gibbs-Thomson sign "
        f"(worth +21.5 K on the shipped defaults) or a dropped rho_c in dH_v fails here. "
        f"THIS IS A REDUNDANT IMPLEMENTATION OF THE SAME LINEARISED EQUATION AND NOT AN "
        f"INDEPENDENT PHYSICAL REFERENCE: it constrains sign, factors and arithmetic and "
        f"constrains neither sigma_e = {1e3 * sigma_e:g} mJ/m^2 nor the linearisation "
        f"itself, which the exclusions state with the kelvin they are worth. On this row "
        f"rho_c = {poly['rho_c_g_per_cm3']:g}"
        + (", which is 1.000, so THIS INPUT cannot test the rho_c factor at all -- a run "
           "on a polymer with rho_c != 1 is what tests it (PVDF/NMP moves 6.9 K)."
           if abs(poly["rho_c_g_per_cm3"] - 1.0) < 1e-12 else
           ", so the rho_c factor is exercised on this input.")))

    gates.append(gate(
        "a_pure_solvent_boundary_does_not_depend_on_the_absent_second_solvent", "numerical",
        pure_invariance_K <= 1e-9 * max(1.0, tm_c),
        f"pure solvent A declared two ways: psi_a = 1 with {sol_b['name']} still named as "
        f"solvent B gives {t_pure_by_composition:.9f} K on V1 = "
        f"{v1_pure_by_composition:.6f} cm^3/mol, and naming {sol_a['name']} as BOTH "
        f"solvents at this run's psi_a = {psi_a:g} gives {t_pure_by_relabelling:.9f} K on "
        f"V1 = {v1_pure_by_relabelling:.6f} cm^3/mol. Both are the same physical system, so "
        f"the difference must be zero: it is {pure_invariance_K:.3g} K, with "
        f"{pure_invariance_v1:.3g} cm^3/mol of it in the mixed molar volume. The two routes "
        f"weight the mixing rules differently, which is why swapping the psi weights in the "
        f"ideal-additivity V1 -- worth 1.49 K on the defaults and 3.75 K at psi_a = 1, and "
        f"invisible to the endpoint chi gate, which probes chi_mix only -- fails here"
        + ("" if pure_invariance_testable else
           ". Solvent A and solvent B are the same shelf row on this input, so the two "
           "routes are the identical arithmetic and the probe is a tautology"),
        applicable=pure_invariance_testable))

    gates.append(gate(
        "the_amorphous_enrichment_has_the_crystallinity_the_right_way_round", "physical",
        xc_limit_error <= 1e-12 and xc_monotone,
        f"phi1_eff = phi1/(phi1 + (1 - Xc) phi2) = {phi1_eff:.9f} at the declared "
        f"Xc = {x_c:g}. Its two exact limits: at Xc = 0 the crystal is absent and the "
        f"diluent sees the bulk composition, {phi1_eff_at_zero_xc:.12f} against "
        f"phi1 = {phi1:.12f}; at Xc = 1 there is no amorphous polymer left and the "
        f"amorphous phase is pure diluent, {phi1_eff_at_full_xc:.12f} against 1. Worst "
        f"error {xc_limit_error:.3g}. Along Xc = {xc_scan} it runs "
        f"{['%.6f' % v for v in xc_scan_values]}, which "
        f"{'rises' if xc_monotone else 'DOES NOT rise'} with Xc as an impenetrable crystal "
        f"requires. Writing Xc in place of (1 - Xc) -- the crystallinity entering the "
        f"enrichment the wrong way round, worth only 0.12 K on the shipped defaults but "
        f"3.90 K at Xc = 0.9, phi2 = 0.30 -- inverts the monotonicity and misses both "
        f"limits by phi2, and this gate is the only thing in the engine that sees it"))

    gates.append(gate(
        "the_dilute_limit_reproduces_van_t_hoff_cryoscopy", "numerical", vh_rel <= vh_tol,
        f"at phi1_eff = {VAN_T_HOFF_PROBE_PHI1:g} and chi = 0 the model depresses the "
        f"lamellar melting point by {dt_probe:.9g} K; the classical cryoscopic closed form "
        f"R Tm_c^2 x1 / dH_u with x1 = (Vu/V1) phi1_eff gives {dt_van_t_hoff:.9g} K, a "
        f"relative deviation of {vh_rel:.4g} against a declared tolerance of {vh_tol:g}. "
        f"The residual is O(dT/Tm_c) and is the linearisation, not an error: van 't Hoff "
        f"is the first-order form of the same criterion. An independent closed form, so a "
        f"wrong k, a wrong Vu/V1 ratio or a dropped R would be caught here and nowhere "
        f"else"))

    gates.append(gate(
        "the_binary_solvent_mixing_rule_reduces_to_each_pure_solvent_chi", "numerical",
        endpoint_worst <= 1e-14 * max(1.0, abs(chi_a_ref), abs(chi_b_ref)),
        f"the single-liquid rule chi_mix = psi_a chi_PA + psi_b chi_PB - psi_a psi_b "
        f"chi_AB evaluated at both endpoints: "
        + "; ".join(f"{label} gives an error of {err:.3g}"
                    for label, err in endpoint_errors)
        + f". Worst {endpoint_worst:.3g}, which is machine precision. Both probes go "
          f"through the same `chi_mix_coefficients` the run used, not a re-written copy of "
          f"it: replacing `- psi_a psi_b chi_AB` with `- chi_AB - 0.01` moves the worst "
          f"endpoint error to 1e-02 and the published boundary by 0.39 K, and the earlier "
          f"inline version of this gate passed on it. What the probes CANNOT discriminate "
          f"is the cross term's psi_a psi_b weighting when chi_AB = 0, because the term "
          f"vanishes identically at both endpoints and at chi_AB = 0 everywhere; this run "
          f"sits at psi_a = {end_a:g} with chi_AB = {chi_ab:g}, contributing "
          f"{-psi_a * psi_b * chi_ab:.6g} to chi_mix, so at chi_AB = 0 the gate is a "
          f"statement about the linear part alone and does not claim more"))

    gates.append(gate(
        "the_athermal_limit_is_the_largest_depression_in_the_model", "physical",
        t_athermal <= t_exact + 1e-9 * tm_c,
        f"chi = 0 puts the boundary at {t_athermal:.4f} K against {t_exact:.4f} K at the "
        f"declared chi_mix({t_exact:.2f} K) = {chi_at_boundary:.6g}. Because the depression "
        f"term is k(phi1_eff - chi phi1_eff^2) and is monotone decreasing in chi, a "
        f"non-negative chi can only RAISE the boundary above the athermal one; a boundary "
        f"below the athermal limit at chi >= 0 would mean the sign of the enthalpic term is "
        f"wrong",
        applicable=(chi_at_boundary >= 0.0)))

    gates.append(gate(
        "the_diluent_depresses_rather_than_elevates_the_crystal_melting_point", "physical",
        t_exact <= tm_c + 1e-9 * tm_c,
        f"boundary {t_exact:.4f} K against the lamellar melting point {tm_c:.4f} K of the "
        f"dry crystal, i.e. a depression of {tm_c - t_exact:.4f} K"
        + ("" if t_exact <= tm_c + 1e-9 * tm_c else
           f". A diluent that ELEVATES the equilibrium melting point is not a diluent: the "
           f"Flory criterion returns this whenever chi_mix phi1_eff > 1, here "
           f"chi_mix = {chi_at_boundary:.4g} at phi1_eff = {phi1_eff:.4f} giving "
           f"{chi_at_boundary * phi1_eff:.4g}, which means mixing costs free energy rather "
           f"than releasing it and the polymer is not dissolving at all. The number above "
           f"is what the equation says and it is not a dissolution temperature")))

    gates.append(gate(
        "the_amorphous_mixture_is_a_single_stable_phase_at_the_boundary", "physical",
        stable,
        f"chi_mix at the boundary is {chi_at_boundary:.6g} against the Flory-Huggins "
        f"spinodal chi_s = 0.5 (1/phi1_eff + 1/(m phi2_eff)) = {chi_spinodal:.6g} for a "
        f"chain of m = {m_segments:.4g} solvent-sized segments at N = {dp_n:g}"
        + ("" if stable else
           f". Above the spinodal the amorphous mixture the crystal melts INTO is itself "
           f"unstable, so melting the crystal does not produce a solution -- it produces "
           f"two liquid phases. Melting is necessary and not sufficient, and the reported "
           f"temperature is the crystal-melting boundary only"
           + (f". chi_mix falls to the spinodal only at {t_demix:.4f} K, so a single phase "
              f"needs that temperature and not this one" if math.isfinite(t_demix) else
              ". chi_mix has no enthalpic part here, so no temperature makes this "
              "composition stable"))))

    gates.append(reference_gate(
        "the_bisection_ladder_reproduces_the_exact_algebraic_boundary", ladder_unc,
        t_exact, "dissolution_boundary_temperature_K", value=t_exact))

    gates.append(gate(
        "two_independent_root_finders_agree_with_the_closed_form", "numerical",
        max(abs(t_bisect - t_exact), abs(t_brentq - t_exact)) <= exact_tol_K,
        f"own-written bisection at {rungs[-1]} halvings gives {t_bisect:.9f} K and "
        f"scipy.optimize.brentq gives {t_brentq:.9f} K, against the closed form "
        f"{t_exact:.9f} K: gaps {abs(t_bisect - t_exact):.3g} K and "
        f"{abs(t_brentq - t_exact):.3g} K at a declared tolerance of {exact_tol_K:g} K. "
        f"The published value IS the closed form; these two solve the criterion the closed "
        f"form claims to invert, so a sign slip in the chi phi1_eff^2 term or a "
        f"mis-assembled phi1_eff would separate them from it. Evaluating a closed form "
        f"cannot catch that and nothing else in this engine would"))

    if ok_plot:
        gates.append(gate(
            "the_flory_plot_inversion_recovers_the_published_heat_of_fusion", "numerical",
            math.isfinite(dh_rel) and dh_rel <= dh_tol,
            f"solving the boundary at phi1_eff = {FLORY_PLOT_PHI1[0]:g}..."
            f"{FLORY_PLOT_PHI1[-1]:g} and fitting the literature's own Flory plot -- "
            f"(1/Tm - 1/Tm_c)/phi1 against phi1, whose intercept is R Vu/(dH_u V1) -- "
            f"recovers dH_u = {dh_recovered:.6g} J/mol against the shelf's published "
            f"{poly['dH_u_J_per_mol']:g} J/mol, a relative deviation of {dh_rel:.4g} at a "
            f"declared tolerance of {dh_tol:g}. This is the inverse of the measurement the "
            f"published number came from, so it confronts k = R Vu/(dH_u V1), the Vu/V1 "
            f"ratio, the mixed molar volume and the fit itself with a handbook value "
            f"rather than with itself. IT IS BLIND TO Tm_c BY CONSTRUCTION AND IS NOT A "
            f"CONFRONTATION OF THE WHOLE CHAIN: the plot fits "
            f"(1/Tm - 1/Tm_c)/phi1 against phi1, so however Tm_c was built it subtracts "
            f"out to first order. An independent review demonstrated this by execution -- "
            f"flipping the Gibbs-Thomson sign and dropping rho_c from dH_v both leave this "
            f"leg passing -- and the Gibbs-Thomson block is confronted instead by "
            f"`the_lamellar_melting_point_matches_an_independently_written_gibbs_thomson_"
            f"solve`. What it also cannot confront is a measured depression pair: the "
            f"number on the right of this comparison is the same shelf row the boundary "
            f"was computed from"))
        gates.append({
            "name": "the_flory_plot_inversion_recovers_the_declared_chi",
            "kind": "numerical",
            "status": ("passed" if math.isfinite(chi_rec_err) and chi_rec_err <= chi_rec_tol
                       else "warning"),
            "detail": (
                f"the same fit's slope recovers chi = {chi_recovered:.6g} against "
                f"chi_mix(Tm_c) = {chi_at_tm_c:.6g}, the value the dilute end of the plot "
                f"actually sits at, a difference of {chi_rec_err:.4g} at a declared "
                f"tolerance of {chi_rec_tol:g}. At chi_enthalpic_fraction = 0 the plot is "
                f"EXACTLY linear and this is machine precision; at "
                f"chi_enthalpic_fraction = {f_h:g} chi varies over the scan and the fit "
                f"absorbs the curvature, so a miss here is the linearisation of a "
                f"temperature-dependent chi and is graded a warning rather than a failure. "
                f"chi_mix at the reported boundary is {chi_at_boundary:.6g}, which is a "
                f"different temperature and a different number")})
    else:
        gates.append({
            "name": "the_flory_plot_inversion_recovers_the_published_heat_of_fusion",
            "kind": "numerical", "status": "not_applicable",
            "detail": ("the dilute scan this inversion needs has no boundary at some of "
                       "its compositions, so the published heat of fusion was not "
                       "confronted on this input")})

    # THE TEETH OF THE CHI CONFRONTATION LIVE IN THE SPREAD, NOT IN THE COVERAGE. An
    # independent review found that the coverage gate below -- which asks whether the
    # caller's declared chi band contains the Hansen estimate -- goes green the moment the
    # caller declares a LOOSER chi_uncertainty: at 0.10 the warning the shipped defaults
    # earn disappears entirely, so the one gate that confronts this engine's chi with a
    # second model could be silenced by widening an input, which also widens the published
    # interval. That is the wrong incentive in both directions at once. The graded,
    # FAILABLE confrontation is therefore this gate, which measures the distance between
    # the two chi models and does not look at the declared band at all.
    if math.isfinite(t_hansen):
        warn_bar_K = 0.5 * spread_tol_K
        spread_status = ("passed" if hansen_spread_K <= warn_bar_K else
                         "warning" if hansen_spread_K <= spread_tol_K else "failed")
        gates.append({
            "name": "the_two_chi_models_put_the_boundary_within_the_declared_spread",
            "kind": "numerical", "status": spread_status,
            "detail": (
                f"the declared chi puts the boundary at {t_exact:.4f} K. An INDEPENDENT "
                f"chi that uses no declared value anywhere -- a Hansen regular-solution "
                f"estimate chi = {chi_s0:g} + {hansen_prefactor:g} V1 (dDelta)^2 / RT from "
                f"solubility parameters alone, with (dDelta)^2 = {hansen_sq:.4g} MPa and "
                f"V1 = {v1_mix:.4g} cm^3/mol, giving chi = {chi_hansen_at_boundary:.4g} at "
                f"its own boundary -- puts it at {t_hansen:.4f} K. The two chi models are "
                f"{hansen_spread_K:.4f} K apart, against a declared tolerance of "
                f"{spread_tol_K:g} K and a warning bar of {warn_bar_K:g} K. Past the "
                f"tolerance, which chi model was used decides the answer rather than "
                f"modifying it. THIS GATE DOES NOT READ chi_uncertainty: declaring a "
                f"looser allowance cannot quiet it, which is the whole reason it is here "
                f"and the coverage gate below is not the graded one. What it does NOT do "
                f"is confront either chi with a measurement -- one is declared by the "
                f"caller and the other is a two-parameter correlation -- so agreement here "
                f"is two models agreeing and not evidence that either is right")})
    else:
        gates.append({
            "name": "the_two_chi_models_put_the_boundary_within_the_declared_spread",
            "kind": "numerical", "status": "not_applicable",
            "detail": ("the Hansen regular-solution chi admits no boundary at any positive "
                       "temperature on this input, so there is no second estimate to "
                       "measure a spread against and this gate cannot be evaluated")})

    if d_chi > 0.0 and math.isfinite(t_hansen):
        covered = min(t_chi_lo, t_chi_hi) <= t_hansen <= max(t_chi_lo, t_chi_hi)
        gates.append({
            "name": "the_declared_chi_uncertainty_covers_an_independent_chi_estimate",
            "kind": "numerical",
            "status": ("passed" if covered else "warning"),
            "detail": (
                f"the declared chi uncertainty of {d_chi:g} puts the boundary inside "
                f"[{min(t_chi_lo, t_chi_hi):.4f}, {max(t_chi_lo, t_chi_hi):.4f}] K, a "
                f"half-width of {0.5 * abs(t_chi_hi - t_chi_lo):.4f} K. The independent "
                f"Hansen boundary at {t_hansen:.4f} K, {hansen_spread_K:.4f} K from the "
                f"reported value, is {'inside' if covered else 'OUTSIDE'} it. "
                + ("" if covered else
                   f"A declared band that does not contain an independent estimate of the "
                   f"same quantity is a band about the caller's confidence and not about "
                   f"the answer. ")
                + f"THIS GATE IS A STATEMENT ABOUT THE CALLER'S DECLARED BAND AND IS "
                  f"GRADED NO WORSE THAN A WARNING, because it can be made to pass by "
                  f"declaring a wider chi_uncertainty -- at 0.10 on the shipped defaults it "
                  f"goes green while the two chi models stay exactly "
                  f"{hansen_spread_K:.4f} K apart. The failable confrontation of the two "
                  f"chi models is `the_two_chi_models_put_the_boundary_within_the_declared_"
                  f"spread` above, which does not read chi_uncertainty at all. Neither chi "
                  f"is measured here: one is declared by the caller and the other is a "
                  f"two-parameter correlation, and the published interval is widened to "
                  f"cover both rather than picking one")})
    else:
        gates.append({
            "name": "the_declared_chi_uncertainty_covers_an_independent_chi_estimate",
            "kind": "numerical", "status": "not_applicable",
            "detail": (f"chi_uncertainty is {d_chi:g}, so no declared band exists to test "
                       f"an independent estimate against. The Hansen regular-solution "
                       f"boundary is still published as a secondary "
                       f"({t_hansen:.4f} K, {hansen_spread_K:.4f} K away), the failable "
                       f"spread gate above still confronts it, and the observable carries "
                       f"not_established rather than an invented band")})

    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {
            "name": "dissolution_boundary_temperature_K",
            "value": t_exact,
            "unit": "K",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "lamellar_crystal_melting_point_K", "value": tm_c, "unit": "K"},
                {"name": "melting_point_depression_K", "value": tm_c - t_exact, "unit": "K"},
                {"name": "depression_from_the_published_equilibrium_melting_point_K",
                 "value": poly["Tm0_K"] - t_exact, "unit": "K"},
                {"name": "gibbs_thomson_fraction_of_Tm0", "value": gibbs_thomson,
                 "unit": "-"},
                {"name": "amorphous_phase_solvent_volume_fraction", "value": phi1_eff,
                 "unit": "-"},
                {"name": "mixed_solvent_molar_volume", "value": v1_mix, "unit": "cm^3/mol"},
                {"name": "flory_slope", "value": k_flory, "unit": "1/K"},
                {"name": "chi_mix_at_the_boundary", "value": chi_at_boundary, "unit": "-"},
                {"name": "chi_mix_at_the_lamellar_melting_point", "value": chi_at_tm_c,
                 "unit": "-"},
                # The interval's two terms, separately named, because a study that has to
                # invent its own bar from a point value will invent the wrong one.
                {"name": "declared_chi_sensitivity_half_width_K",
                 "value": (0.5 * abs(t_chi_hi - t_chi_lo)
                           if math.isfinite(t_chi_lo) else float("nan")), "unit": "K"},
                {"name": "boundary_temperature_at_chi_minus_declared_uncertainty_K",
                 "value": t_chi_hi, "unit": "K"},
                {"name": "boundary_temperature_at_chi_plus_declared_uncertainty_K",
                 "value": t_chi_lo, "unit": "K"},
                {"name": "hansen_regular_solution_boundary_temperature_K",
                 "value": t_hansen, "unit": "K"},
                {"name": "flory_huggins_vs_hansen_boundary_spread_K",
                 "value": hansen_spread_K, "unit": "K"},
                {"name": "chi_from_hansen_regular_solution_at_its_boundary",
                 "value": chi_hansen_at_boundary, "unit": "-"},
                {"name": "hansen_distance_squared_polymer_to_mixed_solvent",
                 "value": hansen_sq, "unit": "MPa"},
                # The athermal extremum and the stability side of the problem.
                {"name": "athermal_boundary_temperature_K", "value": t_athermal,
                 "unit": "K"},
                {"name": "spinodal_chi_at_the_amorphous_composition",
                 "value": chi_spinodal, "unit": "-"},
                {"name": "chain_length_in_solvent_sized_segments", "value": m_segments,
                 "unit": "-"},
                {"name": "liquid_liquid_demixing_temperature_K", "value": t_demix,
                 "unit": "K"},
                # The reference legs' own residuals, published so they can be read
                # instead of the passes.
                {"name": "zero_diluent_limit_residual_K", "value": zero_diluent_residual,
                 "unit": "K"},
                {"name": "independent_gibbs_thomson_lamellar_melting_point_K",
                 "value": tm_c_reference, "unit": "K"},
                {"name": "independent_gibbs_thomson_depression_K",
                 "value": dt_gibbs_thomson, "unit": "K"},
                {"name": "lamellar_melting_point_residual_against_the_independent_solve_K",
                 "value": tm_c_residual_K, "unit": "K"},
                {"name": "pure_solvent_invariance_residual_K",
                 "value": (pure_invariance_K if math.isfinite(pure_invariance_K)
                           else float("nan")), "unit": "K"},
                {"name": "amorphous_enrichment_limit_worst_error",
                 "value": xc_limit_error, "unit": "-"},
                {"name": "published_melting_point_limit_residual_K",
                 "value": published_residual, "unit": "K"},
                {"name": "van_t_hoff_relative_deviation", "value": vh_rel, "unit": "-"},
                {"name": "mixing_rule_endpoint_worst_error", "value": endpoint_worst,
                 "unit": "-"},
                {"name": "recovered_heat_of_fusion", "value": dh_recovered, "unit": "J/mol"},
                {"name": "recovered_heat_of_fusion_relative_deviation", "value": dh_rel,
                 "unit": "-"},
                {"name": "recovered_chi_from_the_flory_plot", "value": chi_recovered,
                 "unit": "-"},
                {"name": "bisection_minus_closed_form_K",
                 "value": t_bisect - t_exact, "unit": "K"},
                {"name": "brentq_minus_closed_form_K", "value": t_brentq - t_exact,
                 "unit": "K"},
            ],
            "polymer": poly["name"],
            "polymer_provenance": poly["provenance"],
            "solvent_a": sol_a["name"],
            "solvent_b": sol_b["name"],
            "solvent_a_volume_fraction": psi_a,
            "miscibility_shelf_hit": shelf_hit,
            "miscibility_gap": list(gap) if gap else None,
            "chi_mix_coefficients": {"constant": c0, "over_T": c1,
                                     "convention": "chi_mix(T) = constant + over_T / T"},
            "hansen_chi_coefficients": {"constant": hansen_c0, "over_T": hansen_c1},
            "mixed_solvent_hansen_parameters": mixed_solvent,
            "root_find_ladder": {"rungs": ladder_labels, "values": ladder,
                                 "uncertainty_if_published_as_discretization": ladder_unc},
            "flory_plot": {"phi1_eff": [float(v) for v in FLORY_PLOT_PHI1],
                           "y_per_K": [float(v) for v in y_plot]},
            "solver": ("closed-form Flory melting-point depression with a "
                       "temperature-dependent Flory-Huggins chi, confronted with an "
                       "own-written bisection tolerance ladder and with "
                       "scipy.optimize.brentq"),
            "solver_invoked": True,
        },
    })


if __name__ == "__main__":
    guard_main(body)
