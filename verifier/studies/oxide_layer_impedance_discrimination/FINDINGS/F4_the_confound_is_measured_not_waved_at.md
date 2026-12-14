# F4 -- An intact film with 29 % bare area reads exactly like the other mechanism

At the selected 1 Hz, the oxide-dominated electrode's own reading depends strongly on its
bare-area fraction:

| bare-area fraction | Re Z(1 Hz) | half-width |
|---|---|---|
| 0 | 41760.2 ohm | 29.2 ohm |
| 0.02 | 29516.2 ohm | 446.1 ohm |
| 0.1 | 13075.3 ohm | 463.9 ohm |
| 0.2 | 7634.1 ohm | 319.2 ohm |
| **0.28** | **5721.6 ohm** | 251.5 ohm |
| **0.29** | **5547.8 ohm** | 244.9 ohm |
| 0.4 | 4158.1 ohm | 189.7 ohm |

The charge-transfer-dominated candidate reads 5576.5 ohm. It is bracketed by the 0.28 and
0.29 records, and the crossing is at a bare-area fraction of **0.288**.

So the selected measurement is a **two-way discrimination conditional on a declared
coverage**, not a three-way one. An intact film with 29 % of its area bare is
indistinguishable at 1 Hz from a leaky film with a slow reaction and 2 % bare. 0.288 is only
1.44x above the engine's own soft ceiling of 0.2, which it describes as the point where "a
film with defects stops being a description of the electrode" -- so the confounding case is
just outside what the engine calls the regime, not comfortably far outside it.

**This cannot be fixed by measuring harder.** The engine's registry exclusion measures
`bare_area_fraction` correlated with the CPE magnitude at **-1.0000** on the default set,
because the bare branch's admittance depends only on the product `f*Q`. No impedance
spectrum determines the fraction. The coverage has to come from somewhere else -- optical,
gravimetric, a known mask area -- or the selected number is ambiguous, and the honest
statement of the design is:

> Measure Re Z at 1.0 Hz. If the bare-area fraction is declared at or below 0.02, a reading
> near 29.5 kohm is the film and a reading near 5.6 kohm is the reaction, separated by 53.7
> of this engine's own interval half-widths. If the bare-area fraction is unknown, the same
> reading of 5.6 kohm is also what an intact film with 29 % bare area gives, and the
> measurement decides nothing.
