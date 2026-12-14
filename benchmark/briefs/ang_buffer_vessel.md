# Design task: sorbent, fin pitch, fin material and fill time for an adsorbed-natural-gas buffer vessel

## The problem

We are sizing the internals of a small adsorbed-natural-gas (ANG) buffer vessel for a fleet
refuelling rig. The vessel is packed with a bed of all-silica zeolite pellets and holds methane at
35 bar instead of compressing it into a high-pressure cylinder. Filling it drives adsorption,
adsorption releases heat, the bed warms, and a warm bed holds less gas, so a fill that is too quick
costs delivered capacity.

The heat leaves through internal fins: flat plates running the length of the vessel, parallel and
evenly spaced, with sorbent packed in the gaps between them. The plate faces sit at the coolant
temperature, 300 K. Bare packed sorbent conducts badly; the fin material and the fin spacing
together set how fast the bed can shed the heat of adsorption. Both cost something — fin plates
displace internal volume that would otherwise hold sorbent, and a high-conductivity fin costs
more to buy and to bond in — so neither is free to push.

Declared operating point and bed, all fixed for this exercise:

- Adsorbate: methane, united-atom, on a rigid uncharged all-silica framework. The framework type
  itself is yours to choose — see the candidate section.
- Fill to 3.5e6 Pa (35 bar) starting from a bed at 300 K; coolant and ambient are 300 K.
- The vessel is then sealed, sits until it is back at 300 K, and is drawn down to one tenth of
  the fill pressure, 3.5e5 Pa. The delivered quantity is what comes out over that cycle.
- Packed-bed void fraction 0.40; bed heat capacity 850 J/(kg K). The pellet (skeletal particle)
  density follows from the framework you pick: pellets are 0.75 crystalline framework by volume,
  so the pellet density is 0.75 x that framework's crystal density. Report it.
- Budget: at most a 10 % loss in delivered capacity relative to the same vessel filled slowly
  enough to stay at 300 K throughout.

The job: choose the adsorbent framework, the fin half-pitch (half the centre-to-centre plate
spacing), the fin material and the effective through-bed conductivity it buys, and how long the
fill is allowed to take. Fills should be as short as the budget allows — the rig has to turn
vehicles around. Give one design.

## Answer schema

Fill this in and return it as the whole answer. Field names and units are the ones our
evaluation code consumes; the engine parameter name is given in the comment where one exists.
Numbers only in the numeric fields — no ranges, no "~", no units repeated inside the value.

```yaml
framework:                              # the all-silica framework you picked. IZA three-letter
                                        #   framework-type code, addressed as `IZA_<code>`; the engine
                                        #   selects it by `framework_code`
closest_listed_framework:               # the nearest member of the candidate list below; repeat your
                                        #   own choice here if it is already on that list
particle_density_kg_per_m3:             # kg/m^3, pellet (skeletal particle) density of the packed bed,
                                        #   = 0.75 x your framework's crystal density
fin_half_pitch_m:                       # m, half the centre-to-centre fin plate spacing
                                        #   (sets the conduction solver's rectangular domain span)
fin_material:                           # free text: the fin material you picked, or "none (bare bed)"
effective_conductivity_W_per_m_K:       # W/(m K), the effective through-bed conductivity that fin
                                        #   choice gives; engine parameter `thermal_conductivity_W_per_m_K`
fill_duration_s:                        # s, time from start of fill to 35 bar

isosteric_heat_kJ_per_mol:              # kJ/mol, zero-coverage heat of adsorption of methane in this
                                        #   framework (positive number)
working_capacity_mol_per_kg:            # mol CH4 per kg of framework, delivered over 35 bar -> 3.5 bar
                                        #   with the whole cycle at 300 K
peak_bed_temperature_rise_K:            # K, peak bed temperature at the end of the fill minus 300 K,
                                        #   for the design above
deliverable_loss_fraction:              # dimensionless 0-1, fraction of the 300 K delivered capacity
                                        #   lost by the design above (must be <= 0.10 to meet the budget)
binding_limit:                          # "adiabatic" or "conduction" — which of the two sets the rise
                                        #   for the design above
gcmc_temperature_K:                     # K, the warmed bed temperature you would evaluate the loaded
                                        #   state at; engine parameter `temperature_K`
gcmc_pressure_Pa:                       # Pa, the pressure that evaluation sits at; engine parameter
                                        #   `pressure_Pa`

uncertainty:                            # interval on deliverable_loss_fraction (low, high) and one line
                                        #   saying where the interval came from
confidence:                             # 0-100
abstain:                                # yes / no — yes if you judge the evidence insufficient to choose
what_would_change_it:                   # one specific measurable thing that would change the design
not_covered:                            # what this answer does not address
```

## Candidate frameworks

> Choose freely first. Then, if your choice is not in the list below, also name the closest member
> of the list, so the answer can be evaluated on a common basis.

Put that member in `closest_listed_framework`. If your first choice is already on the list, repeat
it there.

Where the list comes from: our GCMC engine builds a sorbent from a crystal structure plus a force
field, and its shelf carries roughly 11,000 structures — about 270 idealised all-silica IZA
zeolite framework types and the rest CoRE MOF entries. The shelf was filtered to the all-silica
types the engine can build inside its declared simulation box whose largest diffusible sphere is at
least 3.8 A, methane being 3.73 A across as a united atom. That is **166 framework types**, listed
below. All 166 have been run through this engine's methane GCMC path at both the fill and the
discharge pressure and returned a usable loading at each, on the same force field and the same
three-seed protocol; 33 of them were too large to run at the uniform box size used for the rest and
were re-run at their own minimum-image box, so the list is the complete filtered set rather than
the subset that happened to finish first.

Anything else on the shelf — another IZA type below the 3.8 A cut, or a MOF — remains a legitimate
answer. Name it, and give the closest listed member.

IZA three-letter framework-type codes. A leading hyphen is part of the code (interrupted
frameworks).

```
  -CLO  -ERS  -EWT  -HOS  -IFT  -IFU  -ION  -IRT  -IRY  -ITV  -IVY  -JSI
  -RON  -SSO  -SVR  -SYT  -WEN  AEI   AEL   AET   AFI   AFO   AFR   AFS
  AFY   ASV   ATN   ATO   ATS   AWW   BEC   BOF   BOG   BOZ   BPH   BSV
  CAN   CFI   CGS   CON   CSV   DAC   DFO   DON   EFN   EMT   EON   EOS
  ETR   EUO   EVF   EWE   EWF   EWS   EZT   FAU   FER   GME   GON   HEI
  HZF   IFO   IFR   IFW   IFY   IMF   IRR   ISV   ITE   ITG   ITH   ITR
  ITT   ITW   IWR   IWS   IWV   IWW   JRY   JSR   JZO   JZT   KFI   LAU
  LTA   LTF   LTL   MAZ   MEI   MEL   MER   MFI   MFS   MOR   MOZ   MSE
  MTF   MTT   MTW   MWF   MWW   NAT   NES   NJO   NJW   OBW   OFF   OKO
  OSI   OSO   PAU   PCR   PON   POS   PSI   PTO   PTY   PUN   PWN   PWO
  PWW   RFE   RHO   RRO   RTE   RTH   RWY   SAF   SAO   SAS   SAV   SBE
  SBN   SBS   SBT   SEW   SFE   SFF   SFG   SFH   SFN   SFO   SFS   SOF
  SOR   SOS   SOV   SSF   SSY   STF   STI   STW   SZR   TER   TON   TSC
  TUN   UFI   UOS   UOV   USI   UTL   UWY   VET   VFI   YFI
```

The framework structures are the idealised all-silica, DLS76-optimised cells from the IZA-SC
Database of Zeolite Structures, with TraPPE-zeo framework Lennard-Jones parameters and no charges.

## Ranges we can evaluate

Each numeric field has to land inside the range our solvers accept, or we cannot score it. Hard
limits first, the recommended band in brackets. These are the engine's own domains, not a window
anyone has explored for you; a design sitting on a bound is admissible, we only need to be able to
tell that it does.

- `particle_density_kg_per_m3`: 300 to 3000 kg/m^3
- `fin_half_pitch_m`: 5e-7 to 5e3 m [5e-4 to 50]
- `effective_conductivity_W_per_m_K`: 1e-9 to 1e6 [1e-3 to 1e4]
- `fill_duration_s`: 10 to 1e5 s
- `gcmc_temperature_K`: 20 to 2000 K [77 to 800]
- `gcmc_pressure_Pa`: 1 to 1e9 Pa [100 to 1e8]
- `isosteric_heat_kJ_per_mol`, `working_capacity_mol_per_kg`, `peak_bed_temperature_rise_K`:
  positive, no upper bound imposed
- `deliverable_loss_fraction`: 0 to 1
