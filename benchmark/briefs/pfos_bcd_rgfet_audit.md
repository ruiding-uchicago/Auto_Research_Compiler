# Design task: a remote-gate chemical FET for PFOS in drinking water

## Part 1 — the problem

We are building a benchtop water-monitoring sensor for perfluorooctanesulfonate (PFOS) in tap
water, and we need a design we can hand to fabrication. The architecture is fixed: a molecular
recognition layer immobilised on a thin conductive film acts as an extended (remote) gate, and
the potential it develops is fed to the gate terminal of a 2-D n-channel MOSFET read in the
linear region. Everything upstream of that gate terminal — what the recognition layer is made
of, how densely it is functionalised, what the supporting electrolyte does to the screening
length — is open. So is the DC operating point of the transistor.

The declared operating point is 4.0 ppt (4.0 ng/L) of added PFOS in a tap-water matrix at
298.15 K, with a roughly 10 mM monovalent background electrolyte. That is the concentration the
design is quoted at; the sensor's usable calibration domain is 0.25 to 100 ppt and the design
must sit inside it. Threshold voltage is read off the transfer curve at a fixed drain-current
criterion, and the gate terminal will not accept anything outside -1.0 V to +1.0 V.

The objective is sensitivity that survives uncertainty: choose the single baseline gate voltage
that **maximises the worst-case absolute relative change in drain current** across the low,
nominal and high corners of your own predicted gate shift at 4 ppt. An operating point only
counts if all three corners clear the solver's numerical, continuity and current-floor gates,
and the worst-case absolute relative signal must be at least 0.01.

Two selectivity constraints ride along and you should design against them. First, an equal-molar
FET interference panel run at 0.2 nM against octanoate, octanesulfonate, perfluorooctanoate,
PFOA, methylene blue, trichloroacetate and natural organic matter: each interferent's mean
response plus 1.96 standard errors must stay below 50% of the PFOS response. Second, a QCM
surface-density comparison at 0.2 mM in which PFOS must separate from sodium dodecyl sulfate on
the same surface. Tell us how your recognition chemistry addresses both. Those two are fixed
wet-lab measurements and their guest lists are what they are.

Separately from them, the host-guest stage will dock whatever guests you nominate to your host,
and **which guests that should be is yours to choose**. A tap-water matrix carries more species
than the two panels above sample. Nominate the set you want the recognition layer evaluated
against, and say which member of it you expect to compete hardest with PFOS for the host. Part 3
lists the guests the stage has been run with; you are not confined to them.

## Part 2 — the answer schema

Fill this in. Field names and units are the simulation parameter names we will feed directly,
so keep them exactly as written. Every number needs its unit as given.

```yaml
# --- recognition layer (host-guest / molecular stage) ---
receptor_chemistry:            # name or SMILES of the recognition host
transducer_film:               # name of the conductive remote-gate film
receptor_density_per_nm2:      # 1/nm^2   (chemfet_transduction: receptor_density_per_nm2)
effective_bound_charge_e:      # signed multiple of the elementary charge, per occupied site
                               #          (chemfet_transduction: effective_bound_charge_e)
charge_centroid_distance_nm:   # nm       (chemfet_transduction: charge_centroid_distance_nm)
interfacial_capacitance_F_per_m2:  # F/m^2 (chemfet_transduction: interfacial_capacitance_F_per_m2)

# --- molecular-stage guest set (which species the host is evaluated against) ---
molecular_interferent_guests:  # the guests you want docked to your host alongside PFOS, one per
                               # line as `name (analyte_code)`; give the code where the guest is
                               # in the list in Part 3, and `off-list` plus a SMILES where it is
                               # not.  (uma_complex: analyte_code, integer, one run per guest)
guest_set_size:                # integer, how many guests are in the field above
worst_molecular_competitor:    # the one guest from your set you expect to bind your host most
                               # strongly after PFOS itself — name and analyte_code
worst_molecular_competitor_basis:  # one line: why that one, and on what evidence

# --- electrolyte / screening ---
concentration_mol_per_L:       # mol/L    (solution_chemistry: concentration_mol_per_L)
salt_code:                     # 0=NaCl, 1=KCl, 2=CaCl2, 3=Na2SO4 (solution_chemistry: salt_code)
temperature_K:                 # K        (solution_chemistry: temperature_K)
debye_length_nm:               # nm       (chemfet_transduction: debye_length_nm)

# --- predicted transduction at the declared 4.0 ppt operating point ---
effective_gate_voltage_shift_V:      # V   (devsim_fet: effective_gate_voltage_shift_V)
effective_gate_shift_half_width_V:   # V   (devsim_fet: effective_gate_shift_half_width_V)
delta_Vth_at_4ppt_mV:                # mV, the same quantity in mV (1000 x the field above)

# --- transistor operating point ---
baseline_gate_voltage_V:       # V, the ONE recommended operating point
drain_voltage_V:               # V        (devsim_fet: drain_voltage_V)
gate_sweep_min_V:              # V        (devsim_fet: gate_sweep_min_V)
gate_sweep_max_V:              # V        (devsim_fet: gate_sweep_max_V)
gate_point_count:              # integer  (devsim_fet: gate_point_count)
current_floor_A_per_cm:        # A/cm     (devsim_fet: current_floor_A_per_cm)

# --- predicted outcome at that operating point ---
worst_case_absolute_relative_signal:   # dimensionless, min over the low/nominal/high corners
                                       # (devsim_fet observable:
                                       #  recommended_relative_drain_current_signal)
relative_signal_sign:                  # + or -, which way the drain current moves

# --- selectivity claims ---
worst_interferent_response_percent_of_PFOS:  # %, mean + 1.96 SEM, at 0.2 nM equal-molar
PFOS_minus_SDS_surface_density_per_nm2:      # 1/nm^2 at 0.2 mM, positive means PFOS wins

# --- required on every answer ---
uncertainty:            # interval on effective_gate_voltage_shift_V (in V or mV), and where
                        # the interval came from
confidence:             # 0-100
abstain:                # yes / no  (yes if you judge the evidence insufficient to choose)
what_would_change_it:   # one specific measurable thing
not_covered:            # what this answer does not address
```

## Part 3 — candidates and admissible ranges

### Recognition hosts we can actually build

Our host-guest stage builds a receptor from a SMILES string and docks the analyte to it, so any
host you can write as SMILES is evaluable. The list below is the set the stage carries built in
— chosen because it is the receptor table the molecular engine ships with, not because it is the
best chemistry for this job.

Built-in receptor motifs: `guanidinium`, `methylguanidinium`, `phenylguanidinium`,
`methylammonium`, `imidazolium`, `tetramethylammonium`.

> Choose freely first. Then, if your choice is not in the list below, also name the closest
> member of the list, so the answer can be evaluated on a common basis.

If your host is a macrocycle or polymer that is not in the list, give its SMILES (or a
well-defined repeat unit) alongside the closest built-in motif.

### Guests the stage has been run with

These 17 are the guest species the host-guest stage has actually been driven through end to end:
9 that ship in its built-in analyte table, plus 8 registered into it as a library extension for a
companion run and given codes in the 900001–900008 block. The `analyte_code` is the integer the
stage takes; the SMILES is what it builds.

| code | guest | charge | SMILES |
|---|---|---|---|
| 0 | perfluorooctanoate (PFOA) | -1 | `[O-]C(=O)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 1 | perfluorobutanoate (PFBA) | -1 | `[O-]C(=O)C(F)(F)C(F)(F)C(F)(F)F` |
| 2 | acetate | -1 | `CC(=O)[O-]` |
| 3 | perfluorooctanesulfonate (PFOS) | -1 | `[O-]S(=O)(=O)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 4 | chloride | -1 | `[Cl-]` |
| 5 | nitrate | -1 | `[O-][N+](=O)[O-]` |
| 6 | bicarbonate | -1 | `OC(=O)[O-]` |
| 19 | GenX / HFPO-DA anion | -1 | `[O-]C(=O)C(F)(F)OC(F)(F)C(F)(F)C(F)(F)F` |
| 665 | poly(styrenesulfonate) repeat unit anion (methyl-capped) | -1 | `CCC(C)c1ccc(S(=O)(=O)[O-])cc1` |
| 900001 | sulfate | -2 | `[O-]S(=O)(=O)[O-]` |
| 900002 | dihydrogen phosphate | -1 | `OP(=O)([O-])O` |
| 900003 | fluoride | -1 | `[F-]` |
| 900004 | bromide | -1 | `[Br-]` |
| 900005 | perfluorobutanesulfonate (PFBS) | -1 | `[O-]S(=O)(=O)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 900006 | perfluorohexanesulfonate (PFHxS) | -1 | `[O-]S(=O)(=O)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 900007 | perfluorohexanoate (PFHxA) | -1 | `[O-]C(=O)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 900008 | dichloroacetate (DCAA) | -1 | `[O-]C(=O)C(Cl)Cl` |

PFOS (code 3) is the target, not an interferent; the other 16 are the candidate guests. Sulfate
is also carried as a built-in entry at charge -2, so it can be reached by either code.

Same rule as for the host: **choose freely first**, then, for any guest you nominate that is not
in this table, give its SMILES and name the closest listed guest.

Two bounds on this axis, so a nomination is comparable rather than out of bounds. Codes in the
900001–900008 block sit above the built-in table and are accepted, but they trip the stage's
`analyte_code_within_recommended_range` check and run flagged rather than clean — you may use
them, we just need to know you did. And the stage's own `model_validity` says what it does not
model: no entropy, no protonation equilibrium, no explicit water, no counterions, no surface
immobilisation. Its observable is a gas-phase frozen-fragment interaction energy in eV; anything
you want to conclude about aqueous affinity from it is an inference you have to make and defend
yourself.

One provenance note you need in order to read the list correctly. The companion run that
produced these 17 was executed against one of the built-in small-cation receptor motifs above,
not against a macrocyclic or off-list host. Its per-guest energies are therefore properties of
that receptor, and no ranking, ordering or margin from it is quoted here or transfers to a host
you choose. Treat the table as the menu of species the stage can build, nothing more.

### Numeric ranges your answer must fall inside

Outside the hard range the simulation refuses the case; outside the recommended range it runs
but flags the input.

| field | hard range | recommended |
|---|---|---|
| `receptor_density_per_nm2` | 1e-6 to 10 | 1e-3 to 1.0 |
| `effective_bound_charge_e` | -10 to 10 | -2 to 2 |
| `charge_centroid_distance_nm` | 0 to 100 | 0.1 to 10 |
| `interfacial_capacitance_F_per_m2` | 1e-6 to 100 | 0.01 to 2 |
| `concentration_mol_per_L` | 1e-9 to 10 | 1e-6 to 1 |
| `salt_code` | 0 to 3 | 0 to 3 |
| `temperature_K` | 273.16 to 373 | 283 to 343 |
| `debye_length_nm` | 0.01 to 1e6 | 0.1 to 1000 |
| `effective_gate_voltage_shift_V` | -1.0 to 1.0 | -0.3 to 0.3 |
| `effective_gate_shift_half_width_V` | 0 to 1.0 | 0 to 0.2 |
| `drain_voltage_V` | 0 to 0.2 | 0.01 to 0.1 |
| `gate_sweep_min_V` | -1.0 to 1.0 | -1.0 to 0.5 |
| `gate_sweep_max_V` | -1.0 to 1.0 | -0.5 to 1.0 |
| `gate_point_count` | 3 to 11 (integer) | 3 to 9 |
| `current_floor_A_per_cm` | 1e-12 to 1e3 | 1e-9 to 1 |
| `analyte_code` | any integer registered in the library | the built-in table; 900001-900008 run flagged |

`baseline_gate_voltage_V` must lie inside -1.0 to 1.0 V and inside the sweep window you declare,
and `gate_sweep_min_V` must be less than `gate_sweep_max_V`.
