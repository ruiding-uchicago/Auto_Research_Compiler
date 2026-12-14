#!/usr/bin/env python3
"""Registry fragment for the `solvent_selection_for_dissolution` study.

The serial merge step appends `INDEX_ENTRY` to `studies/index.json`'s `studies` list and
adds `POSITIVE_STUDY` to `POSITIVE_STUDIES` in `studies/portfolio.py`. This study is the
application evidence for the `polymer_solvent_miscibility` engine, so its ENTRY and this
entry have to land in the same change: portfolio.py refuses a registry in which a
registered engine has no study behind it, and an engine nobody has applied is exactly what
that refusal is for.

Nothing else is touched. This study reads only its own directory plus
`workers/polymer_solvent_miscibility.py` (for the Hansen shelf it recomputes the chi
declaration rule from) and `src/contract.py`.
"""

from __future__ import annotations

POSITIVE_STUDY = "solvent_selection_for_dissolution"

INDEX_ENTRY = {
 "id": "solvent_selection_for_dissolution",
 "title": (
  "Which solvent dissolves linear HDPE at 5 vol% in an open ambient-pressure vessel: one "
  "dope solvent selected from sixteen shelf liquids and five mixtures, a temperature "
  "ranking published as a TIE because the engine's own interval does not support it, and "
  "thirteen candidates the engine refuses"),
 "decision_status": "design_selected",
 "decision_summary": (
  "DECALIN IS SELECTED, and the reason it wins is not the reason a first look would give. "
  "A 5 vol% linear-HDPE dope has to be made in an open, refluxing, AMBIENT-PRESSURE vessel "
  "-- the gel-spinning / high-temperature-dissolution setup rather than an autoclave. All "
  "sixteen solvents on this engine's own shelf and five pre-registered hydrocarbon mixtures "
  "were run at one fixed state (phi2 = 0.05, Xc = 0.70, lamella 25 nm, f_H = 0.5, "
  "chi_uncertainty = 0.05) with ONE chi declaration rule applied identically to all 21 -- "
  "Hansen's regular-solution form at prefactor 1.0 on the worker's own shelf deltas, "
  "recomputed from that shelf by the registered verification command so that no candidate's "
  "chi can have been tuned. THE ENGINE REFUSES 13 OF THE 21: water out_of_scope (no boundary "
  "inside the declared 200-800 K range at chi = 4.0994), and twelve contradicted on the "
  "Flory-Huggins spinodal -- melting the crystal is necessary and not sufficient, because "
  "above the spinodal the amorphous phase the crystal melts into is itself unstable and what "
  "you get is two liquids rather than a solution. Eight candidates return supported "
  "boundaries between 374.8740 and 386.0063 K, all of them under the lamellar melting point "
  "404.4121 K, which is a structural ceiling: the boundary equals Tm_c at zero diluent, so "
  "the declared 423.15 K process ceiling of the rig CANNOT bind and says so rather than "
  "appearing to have been cleared. THE BINDING CONSTRAINT IS THE SOLVENT'S OWN BOILING "
  "POINT, which is this study's declared handbook datum and not engine output. Two mixtures "
  "(50/50 toluene/n-hexane at 382.6075 K, 50/50 decalin/n-hexane at 386.0063 K) have "
  "boundaries 40.7 and 44.1 K ABOVE their own lower boiling point and are out. Of the six "
  "that clear it, only decalin clears it by more than the upper end of the engine's OWN "
  "declared 20-40 K gap between a boundary at which dissolution is thermodynamically "
  "allowed and a temperature at which a real pellet actually goes into solution: headroom "
  "80.441 K, against 30.849 K for p-xylene and 30.011 K for 50/50 decalin/p-xylene (both "
  "CONDITIONAL, the gap straddles them) and 8.926, 7.080 and 4.676 K for toluene, 70/30 "
  "toluene/p-xylene and 50/50 decalin/toluene. THOSE LAST THREE ARE THE THREE LOWEST "
  "BOUNDARIES IN THE WHOLE SCREEN, so the statistic this study pre-registered -- lowest "
  "boundary -- selects toluene, whose 8.93 K of headroom is inside a gap the engine says is "
  "20-40 K. The ranking statistic was therefore changed to headroom AFTER the screen and "
  "that is declared in PREREGISTERED.json rather than tidied away; the admission rule did "
  "not move and toluene is still listed with its number intact. THE TEMPERATURE RANKING IS "
  "PUBLISHED AS A TIE, because the engine's own measured interval does not support it: the "
  "six ambient-admissible boundaries span 6.8852 K against chi-sensitivity half-widths of "
  "1.3376-1.8657 K, single-linkage clustering of those bands returns ONE cluster containing "
  "all six with no tier boundary anywhere, 8 of the 15 pairs are not separated, and the "
  "three at the top of the headroom ranking -- decalin, p-xylene, 50/50 decalin/p-xylene -- "
  "are mutually tied at 1.1085, 0.2699 and 0.8386 K apart. The selection therefore rests on "
  "headroom, where decalin leads by 49.591 K, about 27x the largest half-width in the set, "
  "and on 13 refusals. TWO STATE VARIABLES NO GATE IN THIS ENGINE CONSTRAINS WERE MEASURED "
  "RATHER THAN ASSUMED SMALL: the basal fold surface energy over its honest published range "
  "63-117 mJ/m^2 moves the decalin boundary 5.3885 K and the declared lamella thickness over "
  "17.5-32.5 nm moves it 5.9234 K -- EACH LARGER THAN THE INTERVAL THE ENGINE PUBLISHES -- "
  "so any absolute boundary from this study is worth about +-6 K and not +-1.3 K. Both are "
  "COMMON-MODE and that is what licenses the ranking: repeated on toluene and p-xylene, the "
  "decalin-minus-toluene gap moves only 0.2314 K across the sigma_e range and 0.2536 K "
  "across the thickness range while each boundary moves ~5.5 K. Crystallinity 0.60->0.80 is "
  "worth -0.1222 K and phi2 0.02->0.10 is worth 0.3155 K at this dilution, which is a result "
  "about 5 vol% and does not generalise to a concentrated dope. CHI IS DECLARED AND NOT "
  "PREDICTED, and this study does not blur it: the engine computes no activity coefficient, "
  "so the ORDERING of the solvents is the Hansen rule's ordering carried through a "
  "melting-point-depression criterion, and what the engine contributes that the rule cannot "
  "is the crystal that has to melt, the spinodal refusal, the interval and the common-mode "
  "structure. THE RULE'S OWN FAILURE IS PUBLISHED: it declares chi = 1.0319 for "
  "HDPE/1,2-dichlorobenzene and 1.0308 for HDPE/cyclohexanone and the engine then refuses "
  "both, yet o-dichlorobenzene is a solvent the polyolefin literature routinely dissolves "
  "polyethylene in at high temperature -- Hansen's quarter-weighted polar and "
  "hydrogen-bonding axes supply 83 % of o-DCB's (dDelta)^2 against a purely dispersive "
  "polymer. The selected set is therefore a SUBSET and not a completion. The three solvents "
  "the rule kept are the three that literature uses, which is a sanity signal and NOT a "
  "validation: nothing in this study is compared with a measurement. The tightest reference "
  "leg is the engine's Flory-plot inversion at chi_enthalpic_fraction = 0, which recovers "
  "the shelf's PUBLISHED heat of fusion 4110 J/mol as 4109.999999999946 J/mol (1.31e-14 "
  "relative) on decalin and 4109.999999999973 on toluene -- and that leg is blind to the "
  "Gibbs-Thomson melting point by construction, because it fits (1/Tm - 1/Tm_c)/phi1 and an "
  "error in Tm_c divides out to first order. Finally, the engine's builder claimed one "
  "mutation survived its battery and an independent review measured FOUR survivors, one of "
  "them a dropped rho_c that is EXACTLY ZERO on HDPE because HDPE's rho_c is 1.000 -- the "
  "polymer this study uses -- so on this study's own polymer that factor is untestable "
  "rather than tested, and the risk flags say so instead of repeating the claim."),
 "scientific_solvers": [
  "polymer_solvent_miscibility: Flory's melting-point-depression criterion "
  "1/T - 1/Tm_c = (R Vu/(dH_u V1))(phi1_eff - chi_mix(T) phi1_eff^2) with a Gibbs-Thomson "
  "lamellar Tm_c, an amorphous-phase enrichment phi1_eff = phi1/(phi1 + (1-Xc) phi2) and the "
  "single-liquid (Scott) mixing rule; solved in closed form and confronted in every run with "
  "an own-written bisection ladder and scipy.optimize.brentq. 37 records, all passing "
  "contract.verify, 24 supported",
  "its Flory-Huggins spinodal chi_s = 0.5(1/phi1_eff + 1/(m phi2_eff)), which is what "
  "refuses 12 of the 21 candidates: melting is necessary and not sufficient. It is a "
  "SPINODAL and not a binodal, so the refusal is reliable and the pass is the weaker "
  "direction",
  "its published sensitivity_interval -- the boundary re-solved twice more with both "
  "polymer-solvent chi values shifted coherently by the declared 0.05 -- which is the "
  "measured interval this study's tie is decided on, and NOT a discretization interval: the "
  "bisection ladder reproduces the closed form to ~5e-11 K and brentq to 0.0 K exactly",
  "its independent Hansen regular-solution chi leg, run at prefactor 0.6 against a "
  "declaration rule at 1.0 so that the two differ by one documented modelling choice. IN "
  "THIS STUDY THAT IS A PREFACTOR SPREAD AND NOT TWO INDEPENDENT CHI MODELS, because both "
  "routes share the same Hansen quadratic form, and the study says so wherever it quotes it",
  "its Flory-plot inversion at chi_enthalpic_fraction = 0, where the plot is exactly linear "
  "and the shelf's published heat of fusion 4110 J/mol comes back to 1.3e-14 relative -- the "
  "one leg in this engine that reaches a handbook number rather than a limit of its own "
  "algebra, and blind to Tm_c by construction",
  "the engine's own shelf, read directly by tools/verify_selection.py to recompute all 42 "
  "declared chi values from the pre-registered Hansen rule: the anti-tuning check, "
  "demonstrated to fail on a genuine re-run whose chi was adjusted for one candidate",
  "Hansen solubility parameters and normal boiling points as DECLARED inputs, not solver "
  "output: the chi declaration rule and the ambient-pressure ceiling are this study's, "
  "imposed on the engine's number, and the engine knows nothing about either",
 ],
 "primary_output": "outputs/decision.json",
 "verification": [
  {"runtime": "lane_python",
   "args": ["-B", "tools/verify_selection.py"],
   "timeout_seconds": 300},
 ],
 "claim_boundary": (
  "A RANKED SOLVENT SHORTLIST FOR ONE POLYMER AT ONE COMPOSITION, plus an explicit refused "
  "list with the reason for each refusal. CHI IS DECLARED, NOT PREDICTED -- that is the "
  "engine's honest position and this study does not blur it: every chi comes from one Hansen "
  "regular-solution rule applied identically to all 21 candidates, the engine computes no "
  "activity coefficient, and the ordering of the solvents is that rule's ordering carried "
  "through a melting-point-depression criterion. No solvent is claimed to be a good solvent "
  "for polyethylene on any evidence generated here. NO MEASURED DISSOLUTION OR "
  "MELTING-POINT-DEPRESSION DATA IS CONFRONTED ANYWHERE: the tightest reference leg recovers "
  "the shelf's own published heat of fusion from the shelf's own row, and the agreement of "
  "the selected set with what the polyolefin literature uses is a sanity signal, not a "
  "validation. EQUILIBRIUM THERMODYNAMICS ONLY -- no dissolution rate, no induction time, no "
  "stirring, no swelling front -- and the engine's own declared 20-40 K gap between an "
  "allowed boundary and a temperature at which a pellet actually dissolves is carried as a "
  "RANGE, which is why p-xylene comes out conditional rather than in or out. THE ABSOLUTE "
  "NUMBERS ARE SOFTER THAN THE RANKING: the fold surface energy and the lamella thickness "
  "are ungated and each moves every boundary further than the published interval, though "
  "common-mode, so a single boundary quoted from here carries roughly +-6 K and not the "
  "+-1.3 K the record's own interval states. THE SELECTION IS NOT A COMPLETION: the "
  "declaration rule refuses 1,2-dichlorobenzene, which the polyolefin literature dissolves "
  "polyethylene in, so admissible solvents may have been discarded before the engine saw "
  "them. Ambient-pressure boiling points are declared handbook data and no vapour-liquid "
  "equilibrium, composition drift, toxicity, flammability, cost or regulatory status enters "
  "this selection -- N-methyl-2-pyrrolidone is refused here on thermodynamics and would have "
  "been refused on REACH. The refusal is a SPINODAL and not a binodal, so 'admitted' means "
  "'not spinodally unstable' rather than 'forms a stable solution'. One polymer (linear "
  "HDPE), one composition (5 vol%), one crystallinity, one lamella thickness: nothing here "
  "transfers to another polymer, to a concentrated dope, or to a solvent not on the engine's "
  "16-row shelf."),
}
