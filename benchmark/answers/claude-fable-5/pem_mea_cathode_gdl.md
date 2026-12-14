# Cathode GDL specification — answer

## Filled schema

```yaml
# --- the two selections ---
gdl_thickness_um: 75
rated_current_density_A_per_cm2: 2.43

# --- oxygen transport arm ---
o2_path_length_um: 575
porosity: 0.80
tortuosity: 1.5
diffusivity_m2_per_s: 2.2e-5
inlet_concentration_mol_per_m3: 3.86
effective_o2_diffusivity_m2_per_s: 1.17e-5
limiting_current_density_A_per_cm2: 3.04
transport_margin: 1.25

# --- in-plane electron collection arm ---
width_m: 1.0e-3
in_plane_conductivity_S_per_m: 5000
source_density_A_per_m3: 3.24e8

# --- the loss breakdown at the rating ---
concentration_overpotential_mV: 12.2
in_plane_ohmic_loss_mV: 8.1
total_cathode_loss_mV: 20.3
meets_25mV_allowance: yes

# --- required on every answer ---
assumptions: >
  (1) Path length: L-path from the channel/GDL interface to the catalyst layer
  under the middle of the land = through-plane thickness + half the land width
  = 75 um + 500 um = 575 um, treated as a 1-D series diffusion path with a
  single effective diffusivity. (2) Inlet O2 concentration: fully humidified
  air at 101325 Pa and 353.15 K; dry-gas partial pressure 101325 - 47390 =
  53935 Pa, p_O2 = 0.21 x 53935 = 11326 Pa, c = p/RT = 3.86 mol/m^3; no
  down-the-channel depletion (long channels, inlet composition used).
  (3) Tortuosity 1.5 is a literature-based value for uncompressed fibrous
  carbon paper: Bruggeman (tau = eps^-0.5 = 1.12 at eps 0.8) is known to be
  optimistic for fiber mats; Tomadakis-Sotirchos gives ~1.2 (in-plane) to
  ~1.25 (through-plane) at eps 0.8; measured D_eff/D for uncompressed Toray
  papers (Flueckiger et al. 2008, Baker et al. 2009 limiting-current method)
  implies tau ~ 1.4-2.0. Since ~87% of my 575 um path is in-plane (the easier
  direction for a fiber mat), tau = 1.5 is a middle, slightly conservative
  choice. D_eff = D * eps/tau = 2.2e-5 * 0.8/1.5 = 1.17e-5 m^2/s.
  (4) Limiting current at the worst point: j_lim = 4 F D_eff c / L =
  4(96485)(1.173e-5)(3.858)/5.75e-4 = 3.04e4 A/m^2 = 3.04 A/cm^2. Rating =
  j_lim/1.25 = 2.43 A/cm^2. (5) Concentration overpotential (Nernstian
  dilution at the worst-served point): eta = (RT/4F) ln(c_channel/c_cl) =
  (RT/4F) ln(1/(1 - j/j_lim)) = 7.61 mV x ln(5.0) = 12.2 mV at the rating.
  (6) In-plane collection: 1-D Poisson across the 1.0 mm channel span with
  the two flanking land edges as collecting (Dirichlet) boundaries and a
  uniform volumetric source S = j_rated/t = 24300/75e-6 = 3.24e8 A/m^3;
  peak rise at the channel centerline = S W^2/(8 sigma) = j W^2/(8 sigma t)
  = 8.1 mV. (Equivalent to the half-span insulated/collected form
  j w^2/(2 sigma t) with w = 0.5 mm.) Current generated over the land itself
  exits through-plane into the land and adds negligible in-plane rise.
  (7) Material: high-porosity uncompressed carbon paper, eps = 0.80 (list
  member 0.80), in-plane sigma = 5000 S/m (list member 5000), both inside the
  solvers' recommended windows; representative of Toray TGP-H-030-class /
  thin SGL papers (Toray in-plane conductivity ~1.7e4 S/m is above my pick,
  so 5000 S/m is conservative). Thickness 75 um is on the evaluated rung
  list. (8) Extrapolation flag knowingly accepted: source_density = 3.24e8
  A/m^3 exceeds the recommended 1e8 A/m^3 (well inside the 1e9 hard bound).
  This is unavoidable for any thickness below 200 um at ratings above
  ~2 A/cm^2; the flag-free fallback is 200 um / 2.00 A/cm^2 / 14.7 mV total.
  (9) Dry single-phase transport only, per scope.
uncertainty: >
  14 to 36 mV on total_cathode_loss_mV. Obtained by propagating tortuosity
  over 1.2-1.8 (the spread between Tomadakis-Sotirchos, Bruggeman-corrected,
  and measured-Toray values), which moves the concentration overpotential
  from 7.8 to 24.5 mV because the rating sits at 80% of the nominal limiting
  current, plus +/-30% on in-plane conductivity (ohmic 6.2-11.6 mV). The
  interval is strongly asymmetric upward: at tau >= 2.0 the stated rating
  would exceed the physical limiting current entirely.
confidence: 60
abstain: no
what_would_change_it: >
  A measured effective O2 diffusivity (or a limiting-current measurement) on
  the actual paper: if D_eff/D_bulk of the installed sheet is below 0.53
  (i.e., tau > 1.5 at eps 0.80), the limiting current falls below 3.04 A/cm^2
  and the 2.43 A/cm^2 rating must be de-rated to preserve the 1.25x margin
  (e.g., measured tau = 1.8 forces the rating down to ~2.03 A/cm^2).
not_covered: >
  Liquid-water flooding (the dominant real limiter on a fully humidified
  80 C air cathode - a two-phase model would cut the deliverable limiting
  current well below 3 A/cm^2), ORR kinetics and Tafel losses, membrane and
  through-plane GDL/CL ohmic losses, contact resistance and compression
  (which would raise sigma but lower eps and D_eff), down-the-channel O2
  depletion and stoichiometry, land-edge 2-D diffusion relief (my 1-D L-path
  is conservative by ignoring it), thermal effects, mechanical intrusion of
  a 75 um paper into the channel, and long-term degradation.
```

## Reasoning / audit trail

**Operating point.** Total pressure 101325 Pa, saturated at 80 C (p_H2O = 47390 Pa), so the
dry-gas fraction carries 53935 Pa; O2 partial pressure 0.21 x 53935 = 11326 Pa. Ideal gas at
353.15 K: c_O2 = 11326 / (8.314 x 353.15) = 3.86 mol/m^3. This is the channel (inlet)
concentration fed to the transport solver.

**Worst-served point and path.** The catalyst under the middle of a 1.0 mm land is served by
oxygen that enters from the adjacent channel, crosses the GDL thickness, then runs in-plane
under the land for half the land width. Series 1-D path: L = t + 500 um.

**Effective diffusivity.** D_eff = D (eps/tau) = 2.2e-5 x 0.8/1.5 = 1.17e-5 m^2/s. Bruggeman
would give 1.57e-5; measured uncompressed carbon papers sit lower, and 1.17e-5 splits the
in-plane-dominated path sensibly (basis in `assumptions`).

**Limiting current and rating.** j_lim = 4 F D_eff c / L. Sweeping thickness (all at the
1.25x margin, sigma = 5000 S/m, W = 1 mm):

| t (um) | L (um) | j_lim (A/cm^2) | rating (A/cm^2) | ohmic (mV) | eta_conc (mV) | total (mV) | source density (A/m^3) |
|---|---|---|---|---|---|---|---|
| 50 | 550 | 3.18 | 2.54 | 12.7 | 12.2 | 24.9 | 5.1e8 |
| 75 | 575 | 3.04 | 2.43 | 8.1 | 12.2 | 20.3 | 3.2e8 |
| 100 | 600 | 2.91 | 2.33 | 5.8 | 12.2 | 18.1 | 2.3e8 |
| 150 | 650 | 2.69 | 2.15 | 3.6 | 12.2 | 15.8 | 1.4e8 |
| 200 | 700 | 2.50 | 2.00 | 2.5 | 12.2 | 14.7 | 1.0e8 |
| 250 | 750 | 2.33 | 1.86 | 1.9 | 12.2 | 14.1 | 0.75e8 |

The concentration overpotential is pinned at 12.2 mV by the mandated 1.25x margin
(eta = RT/4F x ln 5), so the 25 mV allowance leaves 12.8 mV for the in-plane ohmic term.
Thinner paper shortens the O2 path (raising j_lim roughly as 1/(t + 500 um)) while the ohmic
rise grows as 1/t; the ohmic budget only binds near t = 50 um, which is below commercial
paper. The thinnest commercial-class rung, 75 um, therefore maximizes the rating at
2.43 A/cm^2 with 4.7 mV of budget slack. Both binding rules are met with the stated
parameters: margin = 3.04/2.43 = 1.250, total loss 20.3 mV < 25 mV.

The only compromise is the source-density extrapolation flag (3.24e8 > 1e8 A/m^3
recommended), which is disclosed and accepted; the underlying Poisson physics is linear and
benign there. If the flag is unacceptable, the best flag-free design is 200 um at
2.00 A/cm^2 (total 14.7 mV) — a 22% rating sacrifice.

**Sanity checks.** A 3 A/cm^2-class oxygen-transport limit for humidified ambient-pressure
air through a thin GDL matches published limiting-current measurements on dry-operated
cells; real flooded cathodes limit lower, which is why flooding heads the `not_covered`
list. Units: 4F D_eff c = 385940 x 1.173e-5 x 3.858 = 17.5 A/m; divided by 5.75e-4 m gives
3.04e4 A/m^2. Ohmic: 3.24e8 A/m^3 x (1e-3 m)^2 / (8 x 5000 S/m) = 8.1e-3 V.
