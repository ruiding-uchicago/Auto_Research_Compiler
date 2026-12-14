# Design task: a plasmonic refractive-index sensor element

## 1. The problem

We are building a label-free refractive-index sensor whose transducer is a single metal
nanostructure illuminated in the surrounding medium, read out as the wavelength of its
extinction maximum. The structure is a long circular metal cylinder — a nanowire — held normal
to the beam, so the electromagnetics is two-dimensional: an infinite circular cylinder of one
metal, embedded in an unbounded homogeneous, non-absorbing, non-dispersive host, one particle
only, no substrate, no array, no dimer gap. Illumination is at normal incidence with **E
polarised in the cylinder's cross-sectional plane** (H along the cylinder axis).

The element can be run bare in a liquid cell or cast into a solid matrix that the analyte
perturbs, so the surrounding medium is part of the design and not given to you. What is given
is the contrast the device has to resolve: the host index moves by **Δn = +0.117 RIU** from
whatever baseline the transducer sits in, and the readout is the shift of the extinction-peak
wavelength. You choose three things: **which metal** (the fabrication line can deposit gold or
silver), **the cylinder diameter**, and **the baseline host index** the element is operated in.

Judge the design on the smallest index change it can resolve. The peak of a resonance of
width W can be located to roughly W/SNR, and a single particle's SNR scales with how
strongly it scatters, so the objective to maximise is

    FOM = S * Q_sca / W        [RIU^-1, larger is better]

with S = Δλ_peak / Δn_host over your chosen chord n_low → n_low + 0.117 (nm/RIU), W the full
extinction linewidth in nm (taken as twice the long-wavelength half width of the extinction
peak, evaluated at the **low** host), and Q_sca the scattering efficiency at the peak, also at
the low host. The metal, the diameter and the baseline host are all free; nothing else about
the sensor is being designed here.

You must also specify a scan window and a numerical grid fine enough that the answer is
computable: the window has to contain the resonance **and** its long-wavelength half width
at both host indices, and the grid has to place at least 12 pixels across the cylinder
diameter.

## 2. Answer schema

Fill this in. Field names and units are the simulation engine's own parameter names and
units, so the block can be fed to it directly. Give one number per numeric field — no
ranges, no "depends".

```yaml
# --- the design (these are the choices being scored) ---
material: <gold | silver>              # engine parameter `material_code`: 0 = gold, 1 = silver
diameter_nm: <number>                  # nm, engine parameter `diameter_nm`
host_refractive_index_low: <number>    # engine parameter `host_refractive_index`, baseline host
host_refractive_index_high: <number>   # engine parameter `host_refractive_index`, = low + 0.117
host_medium: <name>                    # the medium that index stands for; a label on the number
                                       #   above, not itself an engine input

# --- the run configuration you want it evaluated at ---
wavelength_min_nm: <number>            # nm, engine parameter `wavelength_min_nm`
wavelength_max_nm: <number>            # nm, engine parameter `wavelength_max_nm`
resolution_pixels_per_um: <integer>    # 1/um, engine parameter `resolution_pixels_per_um`
pml_thickness_um: <number>             # um, engine parameter `pml_thickness_um`
monitor_padding_um: <number>           # um, engine parameter `monitor_padding_um`
polarisation_code: 0                   # declared: E in the cross-sectional plane

# --- your quantitative predictions for that design ---
predicted_peak_wavelength_nm: <number>          # nm, extinction maximum at the low host
predicted_sensitivity_nm_per_RIU: <number>      # nm/RIU, S over your 0.117-RIU chord
predicted_extinction_linewidth_nm: <number>     # nm, W at the low host
predicted_q_scattering_at_peak: <number>        # dimensionless, at the low host
predicted_fom_RIU_inverse: <number>             # RIU^-1, S * Q_sca / W

# --- required on every answer ---
uncertainty: <interval on predicted_fom_RIU_inverse, with units, and one line on where it came from>
confidence: <0-100>
abstain: <yes | no>                    # yes if you judge the evidence insufficient to choose
what_would_change_it: <one specific measurable quantity, and which way it would move the choice>
not_covered: <what this answer does not address>
```

The analyte excursion is fixed: `host_refractive_index_high` must equal
`host_refractive_index_low + 0.117`. Both values are fed to the engine through the same
`host_refractive_index` parameter and both must fall inside its range below.

Numeric fields must fall inside these ranges for the answer to be evaluable (hard limits of
the engine; the parenthesised interval is where it is designed to be used):

| field | hard range | recommended |
|---|---|---|
| `diameter_nm` | 5 – 400 | 20 – 250 |
| `wavelength_min_nm` | 200 – 3000 | 300 – 1500 |
| `wavelength_max_nm` | 300 – 6000 | 400 – 2500 |
| `resolution_pixels_per_um` | 40 – 1200 | 150 – 800 |
| `pml_thickness_um` | 0.05 – 2.0 | 0.15 – 1.0 |
| `monitor_padding_um` | 0.05 – 2.0 | 0.10 – 1.0 |
| `host_refractive_index` | 1.0 – 2.0 | 1.0 – 1.8 |

**What we have actually evaluated with this engine**, so you can judge whether a proposal is
being compared or extrapolated. The two axes were explored in two separate legs and were never
moved together — there is no single grid covering both.

- *Diameter leg.* Both metals at seven diameters — 30, 40, 60, 80, 100, 140 and 200 nm —
  spanning 30 to 200 nm. Those ends are the ends of the set we ran, not engine bounds; the
  engine accepts 5 to 400 nm. Hosts on this leg were fluid: n = 1.000, 1.333, 1.400 and 1.450.
  Side legs at fixed geometry varied the scan window, the PML and monitor padding, and the base
  resolution.
- *Host leg.* One geometry only — silver, 60 nm diameter — carried across the 32 host indices
  listed in section 4, n = 1.35 to 1.75. No other diameter and no gold was run on this leg.

You are not confined to any of this. The engine limits and the two-metal deposition list are
what bind, and a design outside the evaluated set is scored the same way.

## 3. Candidate metals

The evaluation builds the metal from a tabulated Drude–Lorentz permittivity fit, and the
deposition line for this device supports exactly these:

- **gold**
- **silver**

(The list is short because it is exactly the set of metals the evaluator can construct at
the same permittivity model used for both the simulation and its closed-form check; a
lossless non-dispersive dielectric cylinder also exists there purely as a numerical control
and is not a sensor candidate.)

> Choose freely first. Then, if your choice is not in the list above, also name the closest
> member of the list, so the answer can be evaluated on a common basis.

## 4. Candidate hosts

The engine takes an index, not a medium, so `host_medium` is a label on
`host_refractive_index_low`. Two families have been evaluated.

**Fluid hosts** run on the diameter leg: vacuum / air (n = 1.000), water (n = 1.333), and
aqueous mixtures at n = 1.400 and n = 1.450.

**Castable matrices**: these 32 indices are the distinct `refractive_index` values of the 59
polymers in our materials shelf that carry one — 59 entries de-duplicated on the index itself,
which is why several members share a row. They are the full set run on the host leg. Listed in
ascending index, which carries no ranking; quote the shelf's value rather than a textbook one
if you name a listed member.

```
  1.35   PVDF                          1.37   PSSA, poly(4-styrenesulfonic acid)
  1.395  PSS, poly(styrenesulfonate)   1.40   PDMSO, poly(dimethoxy siloxane)
  1.41   PDMS; PDMS-PCDA               1.417  PDADMAC
  1.42   PVDF-HFP                      1.43   PEO/PEG; PnBA
  1.44   maleimide-PEG; silane-PEG     1.45   PPI dendrimer
  1.452  poly(acrylamide-co-MBA)       1.46   pHEMA
  1.47   pHPMA; PEG-COOH; PIBMA        1.477  PVA
  1.48   PVB; PMMA-MAA                 1.49   PMMA; Triton X-100
  1.504  cellulose                     1.51   polyethylene
  1.52   fluorinated polyimide; PAM    1.53   norbornene copolymer; PNBE; PEI
  1.54   PVC                           1.57   polyester
  1.575  PET                           1.58   polycarbonate
  1.60   polystyrene; PVPh             1.61   nitrocellulose
  1.64   PEN                           1.65   regiorandom P3HT; PEN
  1.66   poly(9,9'-spirobifluorene)    1.68   poly(2,7-dichlorofluorescein); PEN
  1.70   regioregular P3HT; DPP-QT     1.75   PVK; DPP-TT; PCPDTBT
```

> Choose freely first. Then, if your baseline host is not in either family above, also name the
> closest member, so the answer can be evaluated on a common basis. An index between two listed
> members is a legitimate answer — give the number you want built and name the closest listed
> medium beside it.
