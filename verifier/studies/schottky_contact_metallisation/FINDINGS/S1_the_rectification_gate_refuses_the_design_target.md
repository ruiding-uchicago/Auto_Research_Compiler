# S1 -- The physical gate `the_contact_rectifies` refuses the design target

## What happens

`schottky_contact_transport` carries a **physical** gate that demands a forward/reverse
current ratio at or above `1 - 1e-9`, measured at a test bias clamped to `0.8 V_bi`. A
failed physical gate maps to the verdict `contradicted`.

An ohmic contact does not rectify. So the better the contact, the more likely this gate
refuses it.

MEASURED, on the record `results/N_refusals/N7_the_contact_is_too_ohmic_to_rectify.json`:

| quantity | value |
|---|---|
| n-Si, N_d | 1e20 cm^-3 |
| phi_b | 0.30 eV |
| rho_c | **7.809491e-09 ohm cm^2** -- the best contact anywhere in this study's 329 runs |
| forward/reverse ratio | 0.709491 |
| failed gates | `the_contact_rectifies`, and nothing else |
| verdict | **contradicted** |
| escalation_required | True |

**30 of this study's 329 runs are refused this way**, and every one of them is in the
low-barrier heavily-doped corner -- the corner a contact engineer is aiming at.

## The caller's knob cannot rescue it

`rectification_test_voltage_V` is a caller parameter, so the obvious move is to shrink the
test bias until the ratio comes back above one. It does not. MEASURED at n-Si 1e20 cm^-3,
phi_b = 0.40 eV:

| test bias asked | ratio |
|---|---|
| 0.5 V (clamped to 0.3704 V) | 0.919194 |
| 0.2 V | 0.630972 |
| 0.1 V | 0.662581 |
| 0.05 V | 0.791242 |
| 0.02 V | 0.908275 |
| 0.01 V | 0.952883 |

The ratio approaches 1 **from below** as the bias falls, which is what a linear ohmic I-V
with a slightly larger reverse tunnelling contribution has to do. The threshold itself --
`ratio >= 1.0 - 1e-9` -- is hardcoded in the worker and is not exposed as a tolerance
parameter, so there is no setting of any caller knob at which this cell passes.

## Why this matters for the selection, and what was done about it

The consequence is not cosmetic. The study's selection is defined to survive a +/-30 %
band on the tunnelling mass. At the selected doping, **the whole minus-30 % branch is
refused**: `results/D_tunnelling_mass_band/F_m133_nd8e19_phi700.json` gives
rho_c = 1.341520e-07 ohm cm^2 with a ratio of 0.951669 and comes back `contradicted`.

So the lower edge of the selected window's mass band is reported as **not certifiable**
rather than interpolated. The band that IS published, [shelf, +30 %], is the band the
engine will certify. Filling in the lower edge from the numbers the refused records
happen to contain would have been quoting a value the engine declined to stand behind.

## The gate's own detail text already knows

The worker composes the gate detail with this clause when the ratio is below 1.05:

> `A ratio this close to unity (...) means the contact is effectively ohmic, which is the
> intended outcome of a heavily doped contact and not a defect`

and then reports `status: failed` anyway, which becomes `contradicted`, which becomes
`recommended_next_action: reject_candidate_on_this_route`. The prose and the machine-readable
field say opposite things, and only the second one is read by
`studies/portfolio.py`, by `gate_summary`, and by any roll-up.

## What a fix would look like (NOT APPLIED)

This is a one-line change inside `workers/schottky_contact_transport.py`, which this study
does not own and did not touch. The shape: the gate should test that the ratio is
**monotone in the right direction** rather than above one -- i.e. that `J(+V)` exceeds
`J(-V)` in the thermionic regime and that the ratio tends to one from below as the contact
becomes degenerate -- or should report `not_applicable` once
`tunnelling_fraction_of_the_zero_bias_conductance` is at unity, since there is no diode
left to check. Either way it belongs to whoever owns the engine, with its own mutation
test, and it is recorded here rather than patched around.
