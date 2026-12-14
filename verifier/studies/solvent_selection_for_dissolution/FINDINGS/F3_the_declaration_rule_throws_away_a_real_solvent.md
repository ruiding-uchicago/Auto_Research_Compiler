# The chi declaration rule throws away a solvent the polyolefin literature uses

Chi is declared, not predicted. This study declares it with one rule for all 21 candidates:
Hansen's regular-solution form, prefactor 1.0, on the worker's own shelf δ values,

    chi(298.15 K) = 0.34 + V1 (dDelta)^2 / (R * 298.15)

That rule gives HDPE/1,2-dichlorobenzene **chi = 1.0319** and HDPE/cyclohexanone
**chi = 1.0308**. At those values the engine's spinodal refuses both: chi_mix at the boundary
(0.9013 for o-DCB) sits above the Flory–Huggins spinodal chi_s (0.5395), so the amorphous
phase the crystal would melt into is itself unstable and the engine returns `contradicted`
rather than the 399.1423 K it computed.

o-Dichlorobenzene and 1,2,4-trichlorobenzene are the standard high-temperature solvents for
dissolving polyolefins — that is what a high-temperature SEC column runs in. A rule that
puts o-DCB above the spinodal for polyethylene is very likely wrong about it. Hansen's
quarter-weighted polar and hydrogen-bonding terms penalise a mildly polar aromatic
(δp = 6.3, δh = 3.3) against a purely dispersive polymer (δp = δh = 0) more than reality
does: those two axes alone contribute 12.6 of the 15.2 MPa in (Δδ)², i.e. 83 % of the
penalty, and they are the two Hansen himself weights by a factor nobody derived.

**This is the rule's failure and not the engine's.** The engine did what it says it does: it
reported what follows from a chi it was handed, and it refused rather than reporting a
number it did not believe. Two consequences for how this study should be read:

1. **The selected set is a subset, not a completion.** There may be admissible solvents this
   rule discarded before the engine ever saw them. Anyone with a measured chi for
   HDPE/o-DCB below about 0.54 should re-run that one candidate; the rest of the screen is
   unaffected because the rule is applied per pair.
2. **The three solvents the rule kept are the three the same literature uses** — decalin,
   p-xylene, toluene. That is a sanity signal about the rule's *positive* direction and it
   is not a validation of anything: no measured number was compared to any number in this
   study.
