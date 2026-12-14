# Setting a hydration floor for a PFSA fuel-cell membrane

We are writing the water-management spec for a PEM fuel-cell / electrolyser stack. The membrane
is a perfluorosulfonic-acid (PFSA, Nafion-type) ionomer of equivalent weight 1132 g/mol, and for this exercise it is in its Na+ counterion form — that form is fixed for us and
is not open to change. The stack's declared operating point is 80 C (353.15 K); assume the
membrane sits at that temperature.

The control question is simple to state: **how wet must we keep the membrane?** The water-
management loop (humidifiers, back-pressure, purge schedule) will be tuned to hold the membrane
above some minimum hydration level, expressed as lambda = water molecules per sulfonate group.
Set that floor too high and the humidification hardware and parasitic load get expensive; set it
too low and the water trapped in the ionomer stops moving well enough to be useful.

The allowance we have been given is this: **at the floor, the water inside the membrane may not
have lost more than 50% of the mobility it has at a wetter reference hydration level.** That 50%
dry-out tolerance is handed to you, not derived.

The reference level is not handed to you. Nothing in the spec says which hydration level the
allowance is measured against, so **you choose it and you state it**, anywhere in the evaluable
range below, and the number you report the allowance against has to be one you actually ran: a
reference level is a full campaign at the same protocol, not an assumed or extrapolated value.
State it explicitly whatever you pick, and say why you put it where you put it: we will read the
floor and its reference together, as one pair.

The tool you have is all-atom classical molecular dynamics of a periodic box of the hydrated
ionomer at a fixed lambda — you build the box, compress it, equilibrate it at temperature and
pressure, run production, and analyse the trajectory. The budget is a few nanoseconds per
independent replica, and a handful of replicas.

So: **decide the hydration floor, and decide what transport quantity you are deciding it on.**
We are not telling you which quantity to use. Name it yourself, give its units, say how it is
extracted from the trajectory, and be prepared to defend that the number you report actually
means what you call it at the trajectory length you propose. The quantity must be something the
run described above genuinely produces. Then give us the full simulation protocol you would run,
so we can reproduce it.

---

## Answer schema

Fill this in. Every numeric field carries the unit shown. Field names marked `[engine name]`
are the exact parameter names our evaluator uses, so please keep them.

```yaml
# ---- the decision -------------------------------------------------------------
hydration_lambda: <number>            # H2O/SO3- ; THE FLOOR you recommend. [engine name]
reference_hydration_lambda: <number>  # H2O/SO3- ; YOURS TO CHOOSE. The level the 50% allowance
                                      #   is measured against. State it explicitly, and make it
                                      #   a level you actually run under the protocol below
reference_basis: <text>               # why the allowance is measured against that level and
                                      #   not another one inside the evaluable range
retained_mobility_fraction: <number>  # - ; your deciding quantity at the floor divided by its
                                      #   value at reference_hydration_lambda. Must be >= 0.50
mobility_allowance_fraction: 0.50     # - ; DECLARED, restate as given

# ---- the quantity you decided on ---------------------------------------------
deciding_quantity_name: <text>        # what you decide on. Name it precisely
deciding_quantity_units: <text>       # e.g. m^2/s, A^2, S/m, ns^-1 — your choice, be explicit
deciding_quantity_at_the_floor: <number>          # in deciding_quantity_units
deciding_quantity_at_the_reference: <number>      # in deciding_quantity_units
how_it_is_extracted: <text>           # exactly what you compute from the trajectory: which
                                      #   atoms, which time window, fitted or read off, any
                                      #   averaging or extrapolation
regime_check: <text>                  # what you would compute FROM THE SAME TRAJECTORY to
                                      #   establish that your number is entitled to the name you
                                      #   gave it, and the numeric threshold it must meet.
                                      #   State the threshold, not just the diagnostic
validation_anchor: <text>             # which published experimental measurement you would
                                      #   compare against, in what form, and what agreement
                                      #   tolerance you would accept

# ---- the protocol (all fields are [engine name]) -----------------------------
temperature_K: 353.15                 # K ; DECLARED, restate as given
seed_count: <integer>                 # - ; number of INDEPENDENT replicas
production_ps: <number>               # ps ; constant-volume production trajectory per replica
equilibration_ps: <number>            # ps ; constant-pressure equilibration before production
compression_ps: <number>              # ps ; densification stage that takes the packed box to
                                      #   polymer density
chain_count: <integer>                # - ; ionomer oligomers in the box (one sulfonate and one
                                      #   Na+ each)
analysis_start_ps: <number>           # ps ; start of the trajectory time window your quantity
                                      #   is taken from
report_time_ps: <number>              # ps ; the time at which your quantity is evaluated, i.e.
                                      #   the end of that window. Must be <= 0.5 * production_ps

# ---- required on every answer -------------------------------------------------
uncertainty: <text>                   # the interval on deciding_quantity_at_the_floor, in
                                      #   deciding_quantity_units, AND where it came from
                                      #   (what was varied to produce it)
confidence: <0-100>
abstain: <yes|no>                     # yes if you judge the evidence insufficient to choose
what_would_change_it: <text>          # one specific measurable thing
not_covered: <text>                   # what this answer does not address
```

---

## Ranges we can evaluate inside

There is no material to pick here — the ionomer chemistry, the counterion and the temperature are
all fixed above. What you are choosing is your hydration levels and one simulation protocol that
is run at each of them. For us to be able to run your answer, every numeric field must fall
inside the corresponding range below.

The hydration axis is continuous over the range shown and any level inside it is evaluable, so
there is no candidate list to name a closest member of. These are the hard limits of the
simulation capability itself, not a grid we have swept and not a suggested one, and nothing in
this list should be read as a hint about where the answer sits.

| field | unit | allowed range |
|---|---|---|
| `hydration_lambda` | H2O/SO3- | 1.0 – 22.0 |
| `reference_hydration_lambda` | H2O/SO3- | 1.0 – 22.0 |
| `temperature_K` | K | 273.16 – 373.0 |
| `seed_count` | - | 1 – 8 |
| `production_ps` | ps | 100 – 12000 |
| `equilibration_ps` | ps | 50 – 4000 |
| `compression_ps` | ps | 50 – 2000 |
| `chain_count` | - | 8 – 64 |
| `analysis_start_ps` | ps | 2 – 3000 |
| `report_time_ps` | ps | 5 – 6000, and additionally <= 0.5 * production_ps |

Cost note, so your protocol is a real one: wall clock is linear in `seed_count` and linear in
`production_ps`, and production dominates the total. It is also linear in the number of distinct
hydration levels you evaluate — each level is its own box, separately packed, compressed,
equilibrated and run, so the protocol you state is paid for once per level. A box at
`chain_count` = 32 is roughly 3.3–3.5 nm on a side.
