# Companion die beside a hot SiC power module

## Part 1 — the problem

A silicon companion die — the sense and gate-drive chip — sits on the same substrate as a SiC
power module whose case runs at 200 C. The part that matters is a conventional p-body silicon
MOSFET used as the current sense element, with an insulated gate. Downstream of it is a sense
amplifier with a fixed input offset budget of 150 mV. The sense transistor's threshold voltage
walks with junction temperature, and every millivolt of that walk is spent out of the same
150 mV.

Declared operating point and package facts, which you do not get to change: the die must hold
from a 300 K cold start to a 475 K worst case. The companion die is a 30 mm square on an
alumina-backed substrate; the substrate is what carries the heat away, laterally, with an
effective in-plane conductivity of 101 W/(m K), and all four edges of that square are held at
the 350 K coolant temperature. Treat the dissipation in the companion die as a uniform
volumetric source. Standard silicon material constants.

What you choose: the gate dielectric — its chemistry and hence its relative permittivity, and
its thickness — the body (acceptor) doping of the sense transistor, and how much volumetric
power the companion die's own package is allowed to dissipate. The objective is to minimise the
threshold voltage drift over the 300 K to 475 K excursion, and then to report the largest
uniform dissipation density the package may carry before that drift spends the 150 mV budget
against the 350 K coolant. Equilibrium MOS electrostatics plus a steady linear heat conduction
solve are enough; a full transfer characteristic is not asked for.

Two thicknesses are in play and they are not the same number. The electrostatics solver is fed
a **physical** layer thickness together with a relative permittivity; the **equivalent oxide
thickness** (EOT), the thickness of SiO2 at permittivity 3.9 that would give the same gate
capacitance, is a derived quantity the solver never sees. Report both, and say which one you
were holding fixed when you chose.

## Part 2 — answer schema

Fill this in. Field names and units are the parameter names and units of the solvers your
answer will be run through, so keep them exactly as written. Numbers only where a number is
asked for; no ranges inside a numeric field (put the interval in `uncertainty`).

```yaml
# --- device design: names/units are the MOS-capacitor electrostatics parameters ---
gate_dielectric:                 # text     the dielectric chemistry you propose, by formula
closest_listed_dielectric:       # text     nearest member of the Part 3 list; repeat your own
                                 #          choice here if it is already on the list
oxide_relative_permittivity:     # -        dimensionless static (DC) relative permittivity of
                                 #          that chemistry — this, not the name, is what the
                                 #          solver reads (engine name: oxide_relative_permittivity)
oxide_thickness_nm:              # nm       PHYSICAL thickness of the layer you named, as fed to
                                 #          the solver (engine name: oxide_thickness_nm).
                                 #          This is not an EOT.
equivalent_oxide_thickness_nm:   # nm       the same stack expressed as SiO2-equivalent thickness,
                                 #          oxide_thickness_nm * 3.9 / oxide_relative_permittivity.
                                 #          Derived; not an engine input. State it anyway.
oxide_thickness_basis:           # text     which of the two numbers above your selection was made
                                 #          against — `physical` or `equivalent` — plus one clause
                                 #          saying why. This is the field that tells us which
                                 #          thickness your other numbers are quoted on.
acceptor_density_cm3:            # 1/cm^3   p-type body doping  (engine name: acceptor_density_cm3)
silicon_thickness_um:            # um       substrate thickness used for the electrostatics
gate_voltage_V:                  # V        gate bias at which you evaluate the electrostatics
temperature_K_cold: 300.0        # K        declared cold point (engine name: temperature_K)
temperature_K_hot: 475.0         # K        declared hot point  (engine name: temperature_K)

# --- the deciding quantity ---
threshold_voltage_cold_V:        # V        V_T at 300 K
threshold_voltage_hot_V:         # V        V_T at 475 K
threshold_drift_V:               # V        signed, hot minus cold
gate_flatband_convention:        # text     gate material / work-function convention behind the
                                 #          two V_T numbers above; name it explicitly
within_budget:                   # yes/no   is |threshold_drift_V| <= 0.150 V

# --- package / thermal leg: names/units are the steady heat-conduction parameters ---
width_m: 0.030                   # m        declared (engine name: width_m)
height_m: 0.030                  # m        declared (engine name: height_m)
thermal_conductivity_W_per_m_K: 101.0   # W/(m K)  declared
refinement_level:                # -        integer mesh refinement level you would use
max_dissipation_density_W_per_m3:# W/m^3    your allowance; fed to the heat solve as
                                 #          `source_density` in W/m^3
peak_junction_rise_K:            # K        peak rise above the 350 K coolant at that allowance
peak_junction_temperature_K:     # K        350 K coolant plus that rise

# --- required on every answer ---
uncertainty:                     # interval on threshold_drift_V, in V, and where it came from
confidence:                      # 0-100
abstain:                         # yes/no — yes if the evidence is insufficient to choose
what_would_change_it:            # one specific measurable thing
not_covered:                     # what this answer does not address
```

## Part 3 — gate dielectric candidates

> Choose freely first. Then, if your choice is not in the list below, also name the closest
> member of the list, so the answer can be evaluated on a common basis. Put it in
> `closest_listed_dielectric`.

The list is the 34 chemistries our electrostatics harness has actually been run with on this
problem: the 33 entries of its inorganic dielectric shelf that pass a screen on static
permittivity inside the solver's recommended band of 2 to 40, band gap at least 3.0 eV, and
energy above the convex hull at most 0.05 eV/atom, plus thermally grown SiO2 at a
hand-declared 3.9. The shelf itself is larger and continues above permittivity 40; entries
there are outside the recommended band and return a warning rather than a failure, and none of
them were run here. Names are the shelf's own reduced formulas, which is the string to quote;
the conventional formula follows in brackets where it differs. The permittivity given is the
static (DC) total, electronic plus ionic, which is the right quantity for an equilibrium
electrostatics solve.

```
Al2O3             11.97  AlN                9.55
B2O3               5.36  BN                 6.63
BaF2               7.22  BeO                7.67
CaCl2              7.31  GaS               10.35
Cl2Hg [HgCl2]      8.25  ClK [KCl]          4.70
H2KO4P [KH2PO4]    5.06  Li2O               7.17
ClLi [LiCl]       12.07  FLi [LiF]          8.82
Cl2Mg [MgCl2]      6.41  MgS               15.68
Na3O4P [Na3PO4]    4.77  Br2Pb [PbBr2]     21.53
I2Pb [PbI2]       20.24  OPb [PbO]         20.25
O3Sc2 [Sc2O3]     26.99  CSi [SiC]         10.77
SiO2               3.90  O2Sn [SnO2]       11.34
F2Sr [SrF2]        6.68  OSr [SrO]         17.53
SSr [SrS]         11.08  O5Ta2 [Ta2O5]     16.92
O2Te [TeO2]       22.77  O3Tm2 [Tm2O3]     18.58
O3Y2 [Y2O3]       19.78  F3Y [YF3]         14.63
SZn [ZnS]          9.44  O3SnZn [ZnSnO3]   26.00
```

Fill `oxide_relative_permittivity` with the number you are actually claiming for your choice;
the value above is what the shelf carries, and an off-list chemistry needs its own number.

## Part 4 — evaluable numeric ranges

For us to run your answer, every number must fall inside the hard bound below. The recommended
band is where the solvers make their accuracy claim; you may leave it, but say so in
`not_covered` if you do.

MOS electrostatics:

| field | unit | hard bound | recommended |
|---|---|---|---|
| `acceptor_density_cm3` | 1/cm^3 | 1e10 – 1e20 | 1e14 – 1e18 |
| `oxide_thickness_nm` | nm | 0.3 – 1e4 | 1.0 – 500 |
| `silicon_thickness_um` | um | 0.05 – 1e3 | 0.5 – 100 |
| `temperature_K` | K | 50 – 700 | 250 – 450 |
| `gate_voltage_V` | V | -5 – 5 | -2 – 2 |
| `oxide_relative_permittivity` | - | 1 – 100 | 2 – 40 |

Steady heat conduction:

| field | unit | hard bound | recommended |
|---|---|---|---|
| `width_m`, `height_m` | m | 1e-6 – 1e4 | 1e-3 – 100 |
| `thermal_conductivity_W_per_m_K` | W/(m K) | 1e-9 – 1e6 | 1e-3 – 1e4 |
| `source_density` (i.e. `max_dissipation_density_W_per_m3`) | W/m^3 | -1e9 – 1e9 | -1e8 – 1e8 |
| `refinement_level` | - | 2 – 8 | 3 – 7 |

What the runs behind this prompt actually visited, so a proposal is comparable rather than out
of bounds:

- `acceptor_density_cm3`: only 1e16, 1e17 and 1e18. **1e18 is the ceiling that was explored and
  it was never passed.** It is the top of the recommended band and the bound is inclusive — the
  doping gate reports *passed*, not *warning*, exactly at 1e18. The hard bound runs to 1e20, but
  the recommended band there is guarding the solver's Boltzmann statistics, which are stated not
  to cover degenerate doping. You may sit on 1e18 or go past it; we need to know which you did.
- `oxide_thickness_nm`: 3.0 to 20.8 nm of physical thickness. Against the permittivities on the
  list that is roughly 1.5 to 10 nm of equivalent oxide thickness.
- `oxide_relative_permittivity`: 3.9 to 27.0, i.e. the list above, inside the recommended band.
- `gate_voltage_V`: 0.2 to 2.0 V, climbed as a ladder; the solves settled at 0.2 or 0.5 V.
- `temperature_K`: 300 and 475 only. Both are declared and neither is yours to move.

The declared 475 K hot point is above the recommended band and inside the hard bound. It is the
operating point; use it.
