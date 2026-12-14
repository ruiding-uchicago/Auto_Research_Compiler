# S2 -- The quantity that decides this selection is the one quantity no gate constrains

## The engine says so itself

From `_registry_fragments/schottky_contact_transport.py`, `ENTRY["exclusions"]`, quoted in
full in `outputs/decision.json` under `risk_flags[0].engine_exclusion_verbatim`:

> NO GATE CONSTRAINS THE ABSOLUTE SCALE OF E_00, i.e. of the tunnelling mass. [...] a 30 %
> error in m_tunnel (published silicon values disagree by about that much) is worth roughly
> a factor 8 in rho_c.

The engine's reviewer found this by mutation: multiplying E_00 by 1.3 on one line moved the
reference case by a factor 8.37 with 16 of 16 applicable gates passing and the verdict
still `supported`. A gate (`the_tunnelling_energy_scale_agrees_with_the_depletion_field`)
was added afterwards and catches the *code* error. It cannot catch a wrong *mass*, because
m_tunnel enters both spellings of E_00 from the same shelf entry.

## What that is worth on this study's design surface

The engine exposes the lever as a caller parameter, `tunnelling_mass_override`, which the
fragment says exists "precisely so the reader owns it". This study takes it up: the whole
silicon grid and the 4H-SiC line were re-solved at the shelf mass raised and lowered 30 %.

Silicon, 300 K, ohmic window edge (the barrier at which rho_c crosses 1.0e-6 ohm cm^2):

| N_d (cm^-3) | m_t = 0.133 | m_t = 0.19 (shelf) | m_t = 0.247 | band width |
|---|---|---|---|---|
| 1e19 | 0.3459 eV | 0.3109 eV | 0.2893 eV | 0.057 eV |
| 2e19 | 0.4692 eV | 0.4111 eV | 0.3749 eV | 0.094 eV |
| 5e19 | 0.7534 eV | 0.6452 eV | 0.5775 eV | 0.176 eV |
| 8e19 | refused (S1) | 0.8320 eV | 0.7403 eV | >= 0.092 eV |

4H-SiC at 1e20 cm^-3, whose tunnelling mass the engine's own exclusions call the least
certain entry in its shelf: 1.0836 / 0.9206 / 0.8183 eV, a band **0.27 eV wide**.

At the selected point the same lever is a factor 2.096 in rho_c
(3.224777e-07 -> 6.759948e-07 ohm cm^2). At the tie point it is a factor 5.27 across the
full band (2.489891e-07 -> 1.313232e-06).

## The comparison that makes this the finding

The engine publishes an uncertainty on every one of those records. It is the three-rung
energy-grid ladder, and at the selected point its **relative half-width is 4.8903e-06**.

- the interval the engine publishes: 5e-06 relative
- the move produced by a 30 % change in an ungated shelf constant: 1.1e+00 relative

**Five orders of magnitude.** Every one of those runs is `supported`, every applicable gate
passes, and `escalation_required` is `False` on all of them. Nothing in the record warns
the reader that the narrow interval is a statement about a quadrature and not about the
answer -- except the engine's exclusions, which say it plainly and which no machine-readable
consumer reads.

## What the study did with it

1. The pass rule was tightened before anything was selected: a metallisation is SELECTED
   only if it clears the target at the shelf mass **and** at the shelf mass raised 30 %.
2. Five metallisations that clear only at the shelf mass are **published as ties**, not as
   passes -- including phi_b = 0.60 eV on 5e19 cm^-3 n-Si, which is the pairing most
   likely to be asked about.
3. The window edges are published as bands, not as numbers.

There is nothing in this engine or in this lane that can break those ties: E_00 is defined
by that mass, both Padovani-Stratton references and the depletion-field identity read the
same shelf entry, and no measured rho_c exists here to confront. **A measurement is what
breaks them**, which is exactly why the decision's `validation_status` is
`in_silico_candidate_for_wet_lab`.
