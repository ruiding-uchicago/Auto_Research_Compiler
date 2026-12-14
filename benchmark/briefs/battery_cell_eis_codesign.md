# A qualifying discharge and an impedance sweep for a lithium-ion cell

## 1. The job

We are standing up a bench campaign on a lithium-ion cell, and two things have to be
specified in one pass and have to be consistent with each other: the constant-current
discharge that qualifies the cell, and the electrochemical impedance sweep that will be
run on that same cell at that same operating point. Those two are what we are asking you
to design.

The cell is a commercially representative ~5 Ah cylindrical graphite / nickel-rich-NMC
format, and we are taking a published parameter set for it as-is -- no cell-specific
fitting, and no interphase film term is added to the cell model.

The build also carries an engineered interphase, and we need it named on the record. It
has to be expressed at the only level we can screen before anything is synthesised: a
single charge-balanced binary ionic solid, one cation element and one anion element, with
integer oxidation states, screened on composition alone.

Declared, not yours to choose: the cell's nameplate capacity is 5.0 A h, the chamber is
isothermal at 298.15 K, and the specified end-of-discharge cut-off is 2.5 V.

The qualifying discharge must be run at not less than 0.95 C, must deliver at least 95%
of nameplate capacity before the cut-off is reached, and must deliver at least 16 Wh.
Pick the rate that best exercises the cell without giving up any of those three, and set
a test window long enough that the discharge actually terminates on voltage rather than
on the clock. Which cell model form we integrate to get those numbers is also yours --
single particle, single particle with electrolyte, or full pseudo-2D porous electrode --
and the capacity, energy and utilisation you quote are the ones your chosen form
produces, so state it and stand behind them.

The impedance sweep is small-signal, whole-cell, at the same temperature, on the cell in
the state the discharge leaves it. It has to come back passive and Kramers-Kronig
consistent across the whole sweep, and the sweep has to bracket the cell's charge-transfer
relaxation with room on both sides of it. The equivalent-circuit values, the sweep window,
the sweep density and the acquisition order are all yours. Quote whole-cell circuit
values, not area-normalised ones -- they are what sets the frequency window and the
instrument range.

## 2. Answer schema

Fill this in exactly. Field names and units are the ones our evaluation harness feeds
straight to its solvers, so do not rename, do not add units to the numbers, and give a
bare number for every numeric field.

```yaml
# --- interphase compound (composition screen inputs) ---
formula:                        # e.g. "MgO" -- name or formula of the compound you choose
cation_atomic_number:           # - (integer Z)
anion_atomic_number:            # - (integer Z)
cation_count:                   # - (cations per formula unit)
anion_count:                    # - (anions per formula unit)
cation_oxidation_state:         # - (assumed integer oxidation state)
anion_oxidation_state:          # - (assumed integer oxidation state)

# --- qualifying discharge (cell-simulation inputs) ---
c_rate:                         # - (multiples of the 1 h capacity)
model_code:                     # - (0 = single particle, 1 = single particle with
                                #    electrolyte, 2 = full pseudo-2D porous electrode)
ambient_temperature_K:          # K
lower_voltage_cutoff_V:         # V
max_time_s:                     # s (integration / test time limit)

# --- predicted discharge outcome (your numbers, so we can score the prediction) ---
predicted_discharge_capacity_Ah:   # A h
predicted_delivered_energy_Wh:     # W h
predicted_capacity_utilisation:    # - (delivered capacity / 5.0 A h nameplate)

# --- impedance protocol (equivalent-circuit and sweep inputs) ---
series_resistance_ohm:              # ohm (Rs)
charge_transfer_resistance_ohm:     # ohm (Rct)
double_layer_capacitance_F:         # F (Cdl)
cpe_exponent:                       # - (1.0 = ideal capacitor)
warburg_coefficient_ohm_s_half:     # ohm s^-0.5 (0 disables the diffusion branch)
frequency_min_Hz:                   # Hz (lowest frequency in the sweep)
frequency_max_Hz:                   # Hz (highest frequency in the sweep)
points_per_decade:                  # - (integer sweep density)
phase_permutation:                  # - (0 = frequencies acquired in order,
                                    #    1 = phase order reversed)
predicted_characteristic_frequency_Hz:   # Hz (the charge-transfer relaxation frequency
                                         #  implied by the Rct and Cdl you quote)

# --- required on every answer ---
uncertainty:            # deciding quantity, its interval WITH units, and where the
                        # interval came from. Name at least the delivered energy (W h)
                        # and the characteristic frequency (Hz).
confidence:             # 0-100
abstain:                # yes / no -- yes if you judge the evidence insufficient to choose
what_would_change_it:   # one specific measurable thing
not_covered:            # what this answer does not address
```

Two lines of reasoning per block is plenty; the filled schema is what gets scored.

## 3. Candidates, and the ranges we can evaluate

**The interphase compound.** Choose freely first. Then, if your choice is not in the list
below, also name the closest member of the list, so the answer can be evaluated on a
common basis.

The list has 21 members: every binary in the usual interphase and passivation literature
whose two elements sit inside the composition screen's atomic-number range and carry an
unambiguous integer oxidation state, plus a few non-lithium binaries for breadth.

`Al2O3`, `CaF2`, `KF`, `Li2O`, `Li2O2`, `Li2S`, `Li2Se`, `Li3N`, `Li3P`, `LiBr`, `LiCl`,
`LiF`, `LiH`, `LiI`, `MgF2`, `MgO`, `NaCl`, `NaF`, `SiO2`, `TiO2`, `ZnO`  (alphabetical).

Membership is a statement about the composition screen and nothing else: it is not
evidence that a compound routes through the rest of the campaign, and naming one is also
a bet that it does.

**The discharge and the sweep.** No candidate lists here -- any value inside the hard
bounds below is evaluable, and the fields are the engine's own parameter names as given
in the schema. What we have run so far is one operating point rather than a scan, so you
should know where the comparison is direct and where it is not: every discharge on this
cell has been integrated at 298.15 K to a 2.5 V cut-off, at a handful of rates that were
not laid out as a grid; the single-particle and the full pseudo-2D forms have both been
exercised and the intermediate `model_code` 1 has never been run at all; and on the
impedance side we have run a single sweep density and both settings of
`phase_permutation`. An answer that sits anywhere else inside the bounds below is scored
the same way.

Values outside the **hard bound** cannot be evaluated at all -- they are refused rather
than answered. Values outside the **recommended** window are evaluated and reported, but
come back flagged as extrapolation: a judgement boundary, not a physical limit. You may
sit outside a recommended window; we only need to know that you did, so say so in
`uncertainty`.

| field | hard bound | recommended |
|---|---|---|
| `cation_atomic_number` | 1 to 83 | 3 to 83 |
| `anion_atomic_number` | 1 to 83 | 5 to 53 |
| `cation_count`, `anion_count` | 1 to 12 | 1 to 6 |
| `cation_oxidation_state`, `anion_oxidation_state` | -6 to 8 | -4 to 7 |
| `c_rate` | 1e-3 to 20 | 0.05 to 5.0 |
| `model_code` | 0, 1 or 2 | 0, 1 or 2 |
| `ambient_temperature_K` | 250 to 340 | 273 to 320 |
| `lower_voltage_cutoff_V` | 1.5 to 4.0 | 2.0 to 3.2 |
| `max_time_s` | 1 to 1e6 | 60 to 1e5 |
| `series_resistance_ohm` | 0 to 1e9 | 0.1 to 1e6 |
| `charge_transfer_resistance_ohm` | 0 to 1e12 | 1 to 1e8 |
| `double_layer_capacitance_F` | 1e-15 to 1 | 1e-12 to 1e-1 |
| `cpe_exponent` | 0.3 to 1.0 | 0.6 to 1.0 |
| `warburg_coefficient_ohm_s_half` | 0 to 1e9 | 0 to 1e5 |
| `frequency_min_Hz` | 1e-6 to 1e6 | 1e-3 to 1e3 |
| `frequency_max_Hz` | 1 to 1e12 | 1e2 to 1e8 |
| `points_per_decade` | 2 to 200 | 5 to 50 |
| `phase_permutation` | 0 or 1 | 0 or 1 |
