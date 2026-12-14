# The top three are a tie on temperature, and the selection had to move off temperature

The six ambient-admissible candidates, with the engine's own measured chi-sensitivity bands:

| candidate | boundary / K | band / K | half-width / K |
|---|---|---|---|
| toluene | 374.8740 | [373.0135, 376.7449] | 1.8657 |
| 70/30 toluene/p-xylene | 376.7205 | [374.9312, 378.5193] | 1.7941 |
| 50/50 decalin/toluene | 379.1241 | [377.5685, 380.6869] | 1.5592 |
| p-xylene | 380.6507 | [379.0075, 382.3020] | 1.6473 |
| 50/50 decalin/p-xylene | 381.4894 | [380.0152, 382.9699] | 1.4774 |
| decalin | 381.7592 | [380.4242, 383.0995] | 1.3376 |

Two statements, and the weaker one is the true one.

**Single-linkage clustering returns one cluster.** Sorted by band, each candidate's band
starts below the highest band already seen, so the union of overlaps swallows all six. There
is no tier boundary anywhere in this table. Reporting tiers would have been reporting an
artefact of where the cut was made.

**Pairwise, 7 of 15 are separated and 8 are not.** The separated ones are all of the form
"a toluene-rich candidate against a decalin- or xylene-rich one": toluene vs the four above
it, and 70/30 toluene/p-xylene vs the three above it. Every pair *within* the decalin/xylene
group is tied — decalin vs p-xylene 1.1085 K, decalin vs 50/50 decalin/p-xylene 0.2699 K,
p-xylene vs 50/50 decalin/p-xylene 0.8386 K, against half-widths of 1.3376–1.6473 K.

Those three are exactly the top three on headroom. So the statistic the selection *is* made
on has to be something other than boundary temperature, and it is: headroom, where decalin
leads p-xylene by 49.591 K and the 50/50 mixture by 50.430 K — 27× the largest half-width in
the table.

The interval is the engine's own `sensitivity_interval`, which is a sensitivity to the
declared chi and not a confidence interval. Widening it with the two ungated state variables
(σ_e and the lamella thickness, ±2.7 and ±3.0 K, measured) makes the temperature tie worse,
not better — but those two are common-mode and do not touch the headroom comparison.
