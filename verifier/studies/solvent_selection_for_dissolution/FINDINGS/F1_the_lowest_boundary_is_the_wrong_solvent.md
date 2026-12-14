# The lowest dissolution boundary picks the wrong solvent

Toluene gives the lowest boundary in the whole screen, 374.8740 K. Decalin gives 381.7592 K,
6.8852 K higher. On the statistic this study pre-registered — lowest boundary below the
declared process ceiling — toluene wins.

Toluene boils at 383.8 K. Its boundary clears its own boiling point by **8.93 K**.

The engine's own exclusion text says a boundary at which dissolution is thermodynamically
allowed sits *routinely 20–40 K below* the temperature at which a real pellet actually goes
into solution, and that the engine has no kinetics with which to close that gap. 8.93 K is
inside that gap. So the candidate with the best number is the one you cannot use, and the
reason is in the engine's own declared limitations rather than in anything this study
measured.

Decalin's boundary is worse by 6.89 K and its boiling point is better by 78.4 K. Headroom
80.44 K against 8.93 K.

This is why the ranking statistic was changed after the screen, and why the change is
declared in `PREREGISTERED.json` instead of being quietly applied. The admission rule did
not move: toluene was admitted then and is admitted now, and the decision lists it under
`admitted_at_equilibrium_but_rejected_once_the_kinetic_gap_is_carried` with its number
intact. What changed is which admitted candidate is called the head.
