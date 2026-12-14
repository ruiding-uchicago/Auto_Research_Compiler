# F1 -- The dc reading separates nothing, by construction, and that is the point

Both candidate electrodes have the same closed-form dc real impedance:

    oxide-dominated        30958.666666666664 ohm
    charge-transfer-dom.   30958.666592988277 ohm
    relative gap           2.4e-09      (7.4e-05 ohm, i.e. 1.7e-7 of the 446 ohm interval)

This was engineered before anything was ranked. The leaky-film candidate's charge-transfer
resistance was solved so the dc limit is unchanged, using the engine's own
`dc_real_impedance_closed_form_ohm` -- one of its two genuine independent references --
rather than the swept spectrum.

**Why it matters.** A linear-polarisation-resistance measurement, or any dc reading, returns
31 kohm for both electrodes and cannot tell them apart at all. If the pair had been built
any other way, the "discrimination" this study selects would have been a resistance reading
in disguise, and the selected frequency would have been "as low as you can go". That is
exactly what the first pass produced and why it was thrown away (see `PREREGISTERED.json`).

The lowest swept frequency, 0.01 Hz, already separates them by 677 ohm = 1.37 half-widths,
because the faradaic candidate approaches its dc limit far more slowly -- its faradaic corner
is at 0.146 Hz against the film electrode's 2.52 Hz. So the usable band opens immediately
below 1 Hz and the whole margin is in the *rate* at which each electrode reaches the same
destination, not in the destination.
