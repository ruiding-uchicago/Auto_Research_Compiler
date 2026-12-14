# oxide_layer_impedance_discrimination

**One measurement setting is selected: read Re Z at 1.0 Hz, on an electrode whose bare-area
fraction is declared at or below 0.02.**

A two-electrode cell reads about 31 kohm of polarisation resistance at an oxide-covered
working electrode. That is equally consistent with a passivating film carrying the
resistance and with a sluggish faradaic reaction carrying it, and the two call for opposite
interventions -- repair the film, or change the catalysis. This study asks which single
frequency, and at which declared electrode condition, the real part of the impedance
separates those two mechanisms by more than the engine's own published interval, and where
it does not separate them at all.

## What makes this a design and not a test

`oxide_stack_eis` is forward-only. It computes the impedance of a declared circuit and never
fits a measured spectrum, so what it can honestly decide is not what an electrode *is* but
which measurement would tell two declared candidates apart. The deliverable is therefore an
instrument setting a person dials, plus the electrode condition that setting is specified
for -- the same shape as `electrochromic_colour_reachability`, which selects one measured
sample and one declared optical density.

The two candidates are **DC-matched**: an intact film (`R_ox` 40 kohm, `R_ct` 2.2 kohm)
against a leaky film with a slow reaction (`R_ox` 4 kohm, `R_ct` 27.04 kohm), with `R_s`,
`C_ox`, `Q`, `alpha` and the bare-area fraction held identical and the second's `R_ct`
solved so both closed-form dc real impedances are 30958.6666 ohm to 2.4e-9 relative. A dc
or polarisation-resistance reading therefore separates them by **exactly zero**, which is
why a frequency has to be chosen at all.

## The ranking statistic, and where the uncertainty comes from

    S(f) = |Re Z_film(f) - Re Z_faradaic(f)| / (half_width_film(f) + half_width_faradaic(f))

Each half-width is **the engine's own `sensitivity_interval`** on that run: the envelope of
Re Z over the elements its SVD identifiability analysis places above a 0.25 relative
standard error at 1 % assumed noise, each perturbed by the declared 5 % element tolerance.
No assumed instrument precision and no literature bar enters the ranking. Both knobs that
set the interval were swept over their whole declared range rather than taken at their
defaults.

## The answer

| | |
|---|---|
| selected frequency | **1.0 Hz** (decade-grid and 0.1-decade-grid argmax) |
| separation there | 23939.7 ohm = **53.66 engine half-widths** |
| the interval it rests on | 446.12 ohm on the film electrode (1.511 % of 29516.15 ohm), 0.0012 ohm on the faradaic one |
| interval-to-interval gap | 23499.8 ohm -- the intervals do not merely miss, they miss by 52.7 half-widths |
| usable band (>= 90 % of the optimum) | 0.5 - 1.585 Hz, a factor of 3.2 |
| discriminating at all (S >= 1) | 0.01 Hz - 16 kHz |
| **published tie** | at and above 20 kHz. At 31.6 kHz: 0.13 ohm of separation against a 0.24 ohm combined half-width, intervals overlapping |
| the trap | the oxide corner at 497 Hz looks like the place to interrogate a film. At 1 kHz the separation is 54 ohm and 8.9 half-widths |
| electrode-condition tier at 1 Hz | S = 184.5 (bare area 0.005), 53.7 (0.02), 26.8 (0.05), 15.9 (0.1), 7.5 (0.2) |
| worst margin over every declared interval knob | 7.9 half-widths, at element tolerance 0.30 |
| the confound | an intact film with **0.288** of its area bare reads the same 1 Hz number as the faradaic candidate at 0.02 |

`bare_area_fraction = 0` looks best of all at 26,203 half-widths and is **excluded by
pre-registration**: with the bare branch absent the fraction has an exactly zero Jacobian
column, the pseudo-inverse gives it variance 0, it is ranked the most identifiable of the
seven elements and never enters the perturbed set. The interval collapses to 0.335 ohm --
a vanishing denominator, not a better electrode. Its record is kept and cited as evidence
of the artefact.

## Layout

    PREREGISTERED.json                     what was fixed before the first job ran, and what was corrected after
    outputs/decision.json                  the selection, the margin, the risk flags, the evidence
    outputs/frequency_separation.csv        S(f) on both grids, with every interval
    outputs/electrode_condition_tier.csv    the tier, with the excluded row marked
    results/F_frequency_scan/               the frequency x electrode-condition sweep
    results/T_interval_ladders/             element tolerance and assumed-noise ladders
    results/E_window_edge/                  where S crosses 1
    results/C_coverage_confound/            the film electrode against its own bare-area fraction
    results/N_negative_control/             non_passive_control = 1, contradicted on purpose
    results/RECORD_MAP.json                 run tag -> archived path
    tools/verify_discrimination.py          re-derives everything above from the records
    FINDINGS/                               the four things a reader should not have to dig for
    RUN_REPORT.md                           how the runs were made, and what was not run

## Read the risk flags

Two of them are the foundation of this study rather than footnotes. The engine's published
primary and its published interval were **both ungated** until an independent review, and
what closes them now is code-versus-code agreement at machine precision, not a
confrontation with any measured impedance. `outputs/decision.json` says exactly what that
is worth and what it is not.
