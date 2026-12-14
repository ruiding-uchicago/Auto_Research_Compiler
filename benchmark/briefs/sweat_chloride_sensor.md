# Design task: the readout for a sweat-chloride triage sensor

## 1. The problem

We are building a wearable sweat-chloride sensor for cystic-fibrosis triage. The clinical job is
to separate a normal result from a positive one: the device has to resolve the step from
30 mmol/L to 60 mmol/L, which is the diagnostic threshold. Everything below is judged on
that one step.

Two readout architectures are on the table and we can build either.

**(a) Potentiometric ion-selective electrode.** A chloride-selective membrane electrode read
against a reference, i.e. what benchtop clinical instruments already use. Nernstian, and it
responds to *activity* in the sample, not to nominal concentration.

**(b) Receptor-functionalised ISFET.** A chloride-binding receptor is tethered to the gate oxide
of a field-effect transistor. Bound chloride puts charge near the gate and shifts the surface
potential; the signal is the change in that potential between the two concentrations.

Declared operating point and fabrication envelope, the same for both arms:

- Sample is treated as an aqueous binary electrolyte at 298.15 K. **Which salt makes up that
  background is yours to choose** — the set we can evaluate is in section 3.
- The two decision concentrations are 30 mmol/L and 60 mmol/L of whichever salt you specify.
  These are the clinical threshold the device is judged on and are not yours to move.
  `concentration_mol_per_L` is the salt molarity; the solver builds the ion inventory from that
  salt's own stoichiometry.
- ISFET arm, fixed by our process: receptor surface density 0.5 per nm^2, interfacial
  capacitance 0.2 F/m^2, and one elementary charge of -1 e delivered per bound chloride.
- Our tether chemistry lets us place the receptor's bound-charge centroid anywhere from 0.3 nm
  (receptor sitting essentially on the oxide) out to 3.0 nm (long flexible tether). You choose
  where.
- Receptor affinity is a synthesis target, not a constraint: assume we can commission a receptor
  at whatever chloride dissociation constant you specify, within the range in section 4.

**Objective:** maximise the differential response, in millivolts, across the 30 → 60 mmol/L step.
Absolute signal level, drift, and packaging are not being judged here.

**Deliverable:** pick one architecture and one electrolyte background, and give the receptor
specification (centroid distance and dissociation constant) that goes with the ISFET arm — give
it even if you pick the electrode, so that both arms can be compared on a common basis. State the
millivolt response you expect from each arm.

## 2. Answer schema

Fill this in exactly. Field names and units are the names and units our solver stack uses, so keep
them verbatim. Every number needs a unit and a bare numeric value (no ranges inside a numeric
field — ranges go in `uncertainty`).

```yaml
readout: <ion_selective_electrode | receptor_isfet>     # your single choice

# --- electrolyte, as passed to the aqueous-electrolyte solver -------------------
# `concentration_mol_per_L`, `temperature_K`, `salt_code` are that solver's own
# parameter names and units.
electrolyte_background: <name>              # -, the background salt you would specify
                                            #    <- YOUR SELECTION
closest_listed_salt: <NaCl|KCl|CaCl2|Na2SO4>  # -, nearest member of the section-3 list;
                                            #    repeat `electrolyte_background` if it is
                                            #    already one of them
salt_code: <0|1|2|3>                        # -, solver parameter; the code for
                                            #    `closest_listed_salt`
                                            #    0=NaCl, 1=KCl, 2=CaCl2, 3=Na2SO4
concentration_low_mol_per_L: <number>       # mol/L, declared: the low decision concentration
concentration_high_mol_per_L: <number>      # mol/L, declared: the high decision concentration
temperature_K: <number>                     # K, declared

# --- receptor / ISFET arm ------------------------------------------------------
charge_centroid_nm: <number>                # nm, distance of the bound-charge centroid
                                            #     from the gate oxide surface
                                            #     <- YOUR SELECTION
kd_mM: <number>                             # mmol/L, receptor chloride dissociation constant
                                            #     <- YOUR SELECTION
receptor_density_per_nm2: <number>          # per nm^2, declared
interfacial_capacitance_F_per_m2: <number>  # F/m^2, declared
bound_charge_e: <number>                    # elementary charges per bound chloride (signed),
                                            #     declared

# --- predicted responses across the 30 -> 60 mmol/L step -----------------------
isfet_response_mV: <number>                 # mV, signed: positive = signal rises with chloride
electrode_response_mV: <number>             # mV, signed
nernst_slope_mV_per_decade: <number>        # mV/decade, the electrode arm's slope you used
selected_response_mV: <number>              # mV, the chosen architecture's response
margin_mV: <number>                         # mV, selected minus the rejected architecture

# --- required on every answer --------------------------------------------------
uncertainty: <interval on margin_mV, in mV, and one sentence on where it came from>
confidence: <0-100>
abstain: <yes|no>                           # yes if the evidence is insufficient to choose
what_would_change_it: <one specific measurable thing>
not_covered: <what this answer does not address>
```

## 3. Candidate electrolyte backgrounds

> Choose freely first. Then, if your choice is not in the list below, also name the closest
> member of the list, so the answer can be evaluated on a common basis.

Unlike our material-shelf tasks, `salt_code` is an enumeration rather than a set of numbers we
hand to the solver, so a background outside this list cannot be run at all — hence
`closest_listed_salt`, which is what actually gets evaluated. Four members. This is the entire
salt table the aqueous-electrolyte solver carries (`SALTS`, codes 0–3), not a shortlist:

| `salt_code` | salt | cation | anion |
| --- | --- | --- | --- |
| 0 | NaCl | Na[+1] | Cl[-1] |
| 1 | KCl | K[+1] | Cl[-1] |
| 2 | CaCl2 | Ca[+2] | Cl[-1] |
| 3 | Na2SO4 | Na[+1] | SO4[-2] |

We hold clean solver runs for all four at 0.010, 0.030, 0.060 and 0.100 mol/L salt, which is the
concentration range this electrolyte model has been exercised over here and brackets both decision
concentrations. If you would specify a physiological or mixed background that is not one of the
four, say so in `electrolyte_background` and give us the closest listed member to run.

## 4. Ranges we can evaluate

Every number you give must fall inside the range below, otherwise we cannot run it. The
electrolyte ranges are the hard bounds of the aqueous-electrolyte solver itself; the recommended
range is where it is trusted. The device ranges are the fabrication envelope described above,
widened where our closed-form arm still evaluates cleanly.

| field | must fall in | comfortable in |
| --- | --- | --- |
| `concentration_low_mol_per_L`, `concentration_high_mol_per_L` | 1e-9 – 10 mol/L | 1e-6 – 1 mol/L |
| `temperature_K` | 273.16 – 373.0 K | 283 – 343 K |
| `salt_code` | 0 – 3 | 0 – 3 |
| `charge_centroid_nm` | 0.05 – 10.0 nm | 0.3 – 3.0 nm |
| `kd_mM` | 1e-3 – 1e6 mmol/L | 1e-2 – 1e4 mmol/L |
| `receptor_density_per_nm2` | 0.001 – 5.0 per nm^2 | 0.01 – 1.0 per nm^2 |
| `interfacial_capacitance_F_per_m2` | 0.01 – 2.0 F/m^2 | 0.05 – 0.5 F/m^2 |
| `bound_charge_e` | -4 – 4 e | -2 – 2 e |

One soft bound to know about: the solver's dilute-solution activity treatment carries an envelope
check that fires above roughly 0.1 mol/L, and that check is written on ionic strength rather than
on molarity, so where it fires depends on which salt you name. A run that trips it still returns a
number, flagged as warned rather than clean. You may sit on that bound; we only need to know you
did, so say so in `uncertainty` or `not_covered` if your choice puts you there.

If you keep the declared operating point and the declared ISFET process numbers, restate them
unchanged rather than inventing new ones — the device numbers you are being asked to choose are
`charge_centroid_nm` and `kd_mM`, plus the electrolyte background in section 3.
