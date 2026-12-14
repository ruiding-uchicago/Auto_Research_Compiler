# F3. The pre-registered ranking criterion and the absolute thickness budget put a
# different film first, and the crossover between them is three angstroms

THE MEASUREMENT. Three supported runs per candidate (the operating point and the
pre-registered 0.9 / 1.1 stencil in f*h) give the logarithmic thickness sensitivity
S = |d ln v / d ln(f*h)| and the slope dv/dh at 500.0 MHz:

| film         | h (nm)   | S        | interval on S | dv/dh ((m/s)/nm) | 0.1 % budget (nm) |
|--------------|----------|----------|---------------|------------------|-------------------|
| gold         |  123.086 | 0.224002 | 9.45e-05      | -7.3045          | 0.548             |
| fused silica | 2602.640 | 0.274264 | 3.98e-05      | -0.4232          | 9.453             |
| aluminium    | 2005.980 | 0.399067 | 1.18e-04      | -0.7955          | 5.028             |

The intervals are propagated from the engine's own published half-widths on the two stencil
rungs. The ordering by S is resolved: gold to fused silica is a gap of 0.050262 against a
combined interval of 1.34e-04, 374x wider; fused silica to aluminium, 791x. It is not a tie.

THE INVERSION. S is a PROPORTIONAL tolerance: it answers "what does a 1 % thickness error
cost?". The candidates' thicknesses differ by 21x, so a proportional error is not the same
physical quantity for gold as for silica. Asking instead "how many nanometres of thickness
error cost 0.1 % in frequency (500 kHz at 500 MHz)?" reverses the order, and by more: 9.453
nm of silica against 0.548 nm of gold, a factor of 17.

THE CROSSOVER. Write a deposition error as a + p*h -- an absolute nm floor plus a fraction
of the target thickness. Gold is preferred only while

    a  <  29.32 * p    nm        (a in nm, p as a fraction)

which at p = 1 % is a floor below 0.293 nm. No deposition and metrology chain has an
absolute floor of three angstroms, so on any real process the selection is fused silica.

WHAT WAS DONE ABOUT IT. The pre-registered criterion is published as registered, with its
winner named (gold) and its numbers intact; the selection follows the absolute budget and
says so, and the crossover is published so the reader can put their own process numbers in.
The criterion change is declared in `selection_margin.the_criterion_correction_declared_
rather_than_hidden` and in a risk flag, and the verification tool re-derives BOTH rankings
from the records and asserts that they disagree -- if a later edit made them agree, that
check fails and the declaration has to be revisited.

A SECOND REASON NOT TO FOLLOW S. Gold is the most acoustically lossy and the softest of the
three films, and this engine is lossless: it cannot see that at all. The pre-registered
criterion's winner is the candidate whose real disadvantages are exactly the ones outside
the engine's equations.
