```yaml
# --- the two selections ---
gdl_thickness_um: 43.1000
rated_current_density_A_per_cm2: 4.309997

# --- oxygen transport arm ---
o2_path_length_um: 501.8542
porosity: 0.88
tortuosity: 1.066004
diffusivity_m2_per_s: 2.2e-5
inlet_concentration_mol_per_m3: 3.857417
effective_o2_diffusivity_m2_per_s: 1.816129e-5
limiting_current_density_A_per_cm2: 5.387497
transport_margin: 1.2500001

# --- in-plane electron collection arm ---
width_m: 0.001
in_plane_conductivity_S_per_m: 20000
source_density_A_per_m3: 9.999993e8

# --- the loss breakdown at the rating ---
concentration_overpotential_mV: 12.24465
in_plane_ohmic_loss_mV: 6.25000
total_cathode_loss_mV: 18.49465
meets_25mV_allowance: yes

# --- required on every answer ---
assumptions: >-
  The oxygen path is the straight-line distance from the nearest channel/land
  edge at the channel-facing surface to the catalyst-layer point beneath the
  land center: sqrt((500 um)^2 + thickness^2). Humidified-channel oxygen
  concentration is 0.21*(101325-47390)/(R*353.15). Bruggeman transport is
  used, with tortuosity = porosity^(-1/2) and
  D_eff = D*porosity/tortuosity = D*porosity^(3/2). Limiting current is
  4*F*D_eff*c_O2/path_length. Concentration loss is
  RT/(4F)*ln[1/(1-j/j_lim)]. The 1.0 mm channel is the span between
  collecting land edges; uniform generation with zero potential at both
  edges gives the peak in-plane rise j*width^2/(8*conductivity*thickness).
  The optimum occurs where the 1.25 transport margin and the engine's
  1e9 A/m^3 hard source-density ceiling meet. Porosity 0.88 and conductivity
  20000 S/m are listed candidates but are both flagged extrapolations beyond
  their respective recommended solver ceilings; the source density is also
  above its recommended window and just below its hard ceiling.
uncertainty: >-
  15.1-24.5 mV. This sensitivity interval applies independent +/-10% variation
  to effective oxygen diffusivity and +/-20% variation to in-plane
  conductivity at the stated rating, taking the worst and best paired corners.
confidence: 72
abstain: no
what_would_change_it: >-
  A measured through-plane effective oxygen diffusivity of the installed
  43.1 um sheet at 80 C and fully humidified gas.
not_covered: >-
  Liquid-water flooding, compression, anisotropic two-dimensional spreading,
  contact resistance, membrane losses, reactant depletion along the channel,
  catalyst kinetics, durability, and manufacturing feasibility of the
  ultrathin sheet.
```
