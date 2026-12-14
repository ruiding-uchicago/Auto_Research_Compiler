# Design task: the electrochemical readout protocol for a blocked-electrode affinity sensor

## Part 1 — the problem

We are building a disposable affinity sensor on a small printed carbon electrode. Receptors are patterned on the surface; when target binds, the complexes occlude electroactive area and the sensor reports binding as a **fall in faradaic current** from a dissolved redox mediator. Recognition chemistry is somebody else's problem — what we need from you is the **interrogation waveform**, how we drive the electrode and when we read the current, plus the component specifications that follow from it.

The cell is declared, do not change it: electrode area 1.0e-5 m^2 (0.1 cm^2); a ferricyanide-class one-electron mediator at 1.0 mol/m^3 (1 mM), diffusion coefficient 7.0e-10 m^2/s, formal potential 0.0 V, standard heterogeneous rate constant 2.0e-5 m/s, transfer coefficient 0.5; aqueous 10 mM 1:1 electrolyte at 298.15 K, quiescent, planar, macroscopic. If you sweep, the window is +0.3 V to -0.3 V; if you step, you start at +0.3 V and hold at -0.3 V. Uncompensated resistance 200 ohm. The potentiostat settles in 1.0e-3 s, and any diagnostic current must be sampled at least 10x past both that settling time and the cell's own RC transient. One measurement plus a recovery of 5x the measurement duration must fit inside a 10 s duty cycle.

Two error sources are declared, both expressed in the same units as the signal — an **apparent blocked-area fraction**, the fractional current change they would be mistaken for. (a) Baseline subtraction of the non-faradaic charging current is imperfect: 5 % of it survives. (b) The electrode's own heterogeneous rate constant may degrade by up to a factor of 2 over the sensor's life, and a fouled electrode must not be mistaken for a bound receptor. Their sum is the readout's systematic floor and must sit **below the 1 % blocked-area fraction the sensor must resolve**.

Subject to that, the objective is to **minimise the receptor domain radius the design requires**: a patterned domain only gives an area-exclusion signal if it is large compared with the diffusion layer grown during the measurement, and "large" here means 3x sqrt(D * t_diagnostic).

Deliver the technique and its timing, then three specifications that follow — the minimum mediator standard rate constant, the minimum receptor domain radius, and the maximum receptor dissociation constant. For the last, assume a saturating receptor monolayer occludes 0.9 of the area, a Langmuir isotherm, and a target concentration of 8.0e-9 mol/m^3 (8 pM). We want specifications, not a detection limit.

## Part 2 — the answer schema

Fill this in completely. Field names and units are the simulator's own parameter names and units so
that the answer can be run without translation. Every numeric field needs a number and its unit;
write `null` only where the field is explicitly marked as not applying to your choice.

```yaml
# ---- the protocol you choose --------------------------------------------------------------
technique: <linear_sweep_voltammetry | sampled_current_chronoamperometry>
boundary_condition_code: <int>      # simulator param. 0 = potential step to a fully driving
                                    # potential (Cottrell limit), 1 = Nernstian reversible linear
                                    # sweep, 2 = Butler-Volmer quasi-reversible linear sweep,
                                    # 3 = Butler-Volmer step held at a finite overpotential
scan_rate_V_per_s: <float | null>   # simulator param, V/s. Your chosen sweep rate; null if you step
sampling_time_s: <float | null>     # simulator param, s. Your chosen step duration and current
                                    # sampling time; null if you sweep
diagnostic_time_s: <float>          # s. Elapsed time from the start of the experiment at which the
                                    # deciding current is read (for a sweep, the time at which the
                                    # peak occurs)
step_potential_V: <float>           # simulator param, V. Potential the electrode is held at in a
                                    # step; echo -0.3 unless your design needs otherwise
initial_potential_V: <float>        # simulator param, V. Echo 0.3 unless your design needs otherwise
final_potential_V: <float>          # simulator param, V. Echo -0.3 unless your design needs otherwise

# ---- what the protocol achieves -----------------------------------------------------------
interfacial_capacitance_F_per_m2: <float>   # F/m^2, simulator param. The interfacial
                                            # (double-layer) capacitance of the electrode you are
                                            # reading, at 298.15 K. The declared cell does not fix
                                            # it: choose the value your design assumes and say in
                                            # one clause where it comes from. State a single number
                                            # you actually used, not a range; Part 3 gives the
                                            # window over which proposals are compared
charging_floor_fraction: <float>            # dimensionless apparent blocked-area fraction from the
                                            # 5 % residual charging current
kinetic_floor_fraction: <float>             # dimensionless apparent blocked-area fraction from the
                                            # factor-of-2 degradation in the electrode rate constant
systematic_floor_fraction: <float>          # dimensionless, the sum of the two above. Must be
                                            # <= 0.01 for the design to be admissible
measurement_cycle_s: <float>                # s, one measurement plus its 5x recovery. Must be <= 10

# ---- the three specifications that follow -------------------------------------------------
minimum_mediator_k0_m_per_s: <float>        # m/s, simulator param name standard_rate_constant_m_per_s.
                                            # The smallest mediator standard heterogeneous rate
                                            # constant for which your protocol still meets the 1 %
                                            # resolution requirement under the declared drift
required_receptor_domain_radius_um: <float> # um, the smallest patterned receptor domain radius at
                                            # which an area-exclusion signal exists at your timing
maximum_receptor_Kd_M: <float>              # mol/L, the largest receptor dissociation constant that
                                            # still clears the readout's floor at 8 pM target

# ---- one independent check ----------------------------------------------------------------
lambda_at_one_percent_below_reversible: <float>
    # dimensionless. The value of Lambda = k0 / sqrt(D * n * F * v / (R * T)) at which a linear
    # sweep's peak current has fallen 1 % below its reversible (Randles-Sevcik) value, for this
    # cell. A property of the electrochemistry, independent of which protocol you chose; give it
    # either way, and say where your number comes from

# ---- required on every answer -------------------------------------------------------------
uncertainty: <interval on systematic_floor_fraction, and where the interval came from>
confidence: <0-100>
abstain: <yes | no>                 # yes if you judge the evidence insufficient to choose
what_would_change_it: <one specific measurable thing>
not_covered: <what this answer does not address>
```

Also give, in three sentences or fewer outside the block, the reasoning that decided the technique
and the timing.

## Part 3 — evaluable ranges

This is a protocol and operating-point problem, not a material-selection one, so there is no
candidate list. Instead, for your answer to be simulated, every value must fall inside the
simulator's admissible range. Hard limits, with the range we can evaluate confidently in brackets:

- `boundary_condition_code`: integer 0 to 3
- `scan_rate_V_per_s`: 1e-5 to 1000 [0.005 to 1.0]
- `sampling_time_s`: 1e-5 to 1e4 [1e-3 to 100]
- `standard_rate_constant_m_per_s`: 1e-12 to 1e3 [1e-7 to 10]
- `initial_potential_V`, `final_potential_V`, `step_potential_V`, `formal_potential_V`: -2.0 to 2.0
  each; the initial potential must be positive of the final one, since this is a reduction
- `transfer_coefficient`: 0.05 to 0.95 [0.3 to 0.7]
- `diffusion_coefficient_m2_per_s`: 1e-14 to 1e-6 [1e-11 to 1e-8]
- `bulk_concentration_mol_per_m3`: 1e-6 to 1e5 [1e-3 to 1e3]
- `electrode_area_m2`: 1e-12 to 1.0 [1e-8 to 1e-2]
- `electrons_transferred`: integer 1 to 4
- `temperature_K`: 253 to 373 [288 to 313]
- `interfacial_capacitance_F_per_m2`: a positive value; our capacitance model covers ionic
  strengths 1e-6 to 5 mol/L [1e-4 to 1] at 273 to 373 K

A design that lands outside a hard limit cannot be scored at all; one outside a bracket is scored
with the simulator's own out-of-envelope flag attached.

What the runs behind this prompt actually visited, so a proposal is comparable rather than out of
bounds:

- `interfacial_capacitance_F_per_m2`: **5.98e-3 to 1.857e-1 F/m^2** (5.98 to 185.7 mF/m^2, a 31x
  spread). Those are not hand-picked numbers: they are the capacitance solver's own output for
  1,002 electrode/electrolyte channels — 988 entries of its two-dimensional material shelf plus 14
  built-in channels, each evaluated at 1, 10 and 100 mM ionic strength, 3,004 supported values in
  all. Both ends are shelf edges rather than solver bounds — the capacitance model itself accepts
  any positive value. Quote whatever number your design assumes; a value inside that window is
  scored against the same comparison set, one outside it carries the out-of-envelope flag. The
  declared cell still fixes the electrolyte the faradaic current is computed in — the window above
  is the range of capacitances this readout has been examined against, not licence to change the
  cell.
- The technique and its timing are yours with no candidate list at all. Nothing narrower than the
  hard limits and brackets above was imposed on `technique`, `boundary_condition_code`,
  `scan_rate_V_per_s`, `sampling_time_s` or `diagnostic_time_s`.
