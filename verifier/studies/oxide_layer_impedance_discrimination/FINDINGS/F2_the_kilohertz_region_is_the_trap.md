# F2 -- The oxide corner is at 497 Hz and is the wrong place to look

The film's own characteristic frequency, `1/(2*pi*R_ox*C_ox)`, is 497.4 Hz on the intact
electrode and 4973.6 Hz on the leaky one. That is a factor of ten apart and it is the
textbook reason to interrogate an oxide in the kilohertz region. Measured, it is the trap:

| declared frequency | separation | half-widths |
|---|---|---|
| 1 Hz (selected) | 23939.7 ohm | 53.66 |
| 316 Hz | 313.7 ohm | 14.64 |
| 1 kHz | 54.3 ohm | 8.86 |
| 3.16 kHz | 7.6 ohm | 3.89 |
| 31.6 kHz | 0.13 ohm | **0.57 -- a tie** |

By 1 kHz both electrodes have fallen to within a couple of hundred ohm of the 12 ohm series
resistance, so there is almost nothing left to differ about. The ratio stays respectable up
to a few kilohertz only because the *interval* shrinks with the signal; the absolute
separation is already three orders below the selected setting.

The separation that does the work at 1 Hz is not the oxide corner at all. It is the
double-layer CPE shunting the charge-transfer resistance: at 1 Hz the CPE's magnitude is
about 4.9 kohm, which is large against the intact film's `R_ct` of 2.2 kohm and small
against the leaky film's 27 kohm, so the same double layer hides one resistance and reveals
the other. That is why the optimum tracks the faradaic corner (2.52 Hz and 0.146 Hz for the
two candidates) and not the oxide corner, and why the risk flags say the selected frequency
does not transfer to an electrode with a different double layer.
