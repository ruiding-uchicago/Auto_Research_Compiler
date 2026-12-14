# Answer — plasmonic refractive-index sensor element (2D metal nanowire, E in-plane)

## Filled schema

```yaml
# --- the design (these are the choices being scored) ---
material: silver                       # engine parameter `material_code`: 1 = silver
diameter_nm: 25
host_refractive_index_low: 1.75        # engine parameter `host_refractive_index`, baseline host
host_refractive_index_high: 1.867      # = 1.75 + 0.117
host_medium: PVK, poly(N-vinylcarbazole)   # listed castable matrix at n = 1.75 on the shelf

# --- the run configuration you want it evaluated at ---
wavelength_min_nm: 300
wavelength_max_nm: 700
resolution_pixels_per_um: 800          # 20 pixels across the 25 nm diameter (>= 12 required)
pml_thickness_um: 0.6
monitor_padding_um: 0.5
polarisation_code: 0                   # declared: E in the cross-sectional plane

# --- your quantitative predictions for that design ---
predicted_peak_wavelength_nm: 407.2
predicted_sensitivity_nm_per_RIU: 107.6
predicted_extinction_linewidth_nm: 57.5
predicted_q_scattering_at_peak: 3.23
predicted_fom_RIU_inverse: 6.0

# --- required on every answer ---
uncertainty: "predicted_fom_RIU_inverse in [4.0, 8.0] RIU^-1. Dominant terms: which Drude-Lorentz
  fit the engine tabulates for silver (Im eps near 410 nm varies ~2x between common fits, moving
  W and Q_sca oppositely, FOM roughly +/-25%), plus FDTD staircase/dispersion error at 20 px per
  diameter (peak shift of a few nm, W broadening of order 5-10%). The Mie-side numerics themselves
  are converged to <1%."
confidence: 60
abstain: no
what_would_change_it: "The extinction linewidth W the engine actually reports for the already-run
  host-leg point (silver, 60 nm, n = 1.75): my closed-form model gives W ~ 183 nm there. If the
  engine's value comes out materially larger (lossier silver fit), the optimum diameter moves up
  toward ~35-40 nm and the FOM drops toward ~4; if it comes out smaller (less lossy fit, e.g.
  Johnson-Christy-like), the optimum moves down toward ~20 nm and pushing the baseline host to
  n_low = 1.883 (n_high = 2.000, the hard limit) becomes worth another ~10% FOM."
not_covered: "Substrate, adhesion layer, particle arrays/dimers and any near-field coupling;
  size-dependent electron surface scattering (at D = 25 nm real silver is broader than the bulk
  permittivity fit used by both the engine and this answer); silver oxidation/sulfidation in the
  matrix; PVK's own absorption tail and dispersion near 410 nm (the engine host is ideal
  non-absorbing, non-dispersive); analyte diffusion kinetics into the cast matrix; fabrication
  polydispersity; and the detailed shot-noise model behind the W/SNR peak-location estimate."
```

## How I got there

**Model.** The geometry is exactly the 2D Mie problem: an infinite circular cylinder at normal
incidence with H along the axis (Bohren & Huffman Case II). I computed Q_ext and Q_sca from the
a_n coefficients, Q = (2/x)[a_0 + 2*sum a_n] (Re for extinction, |a|^2 for scattering), with the
metal built from the Rakic et al. (1998) Lorentz-Drude fits for Ag and Au — the standard
tabulated D-L fit used by FDTD engines with this parameter vocabulary (resolution in px/um, PML
thickness, monitor padding are Meep-style names, and Meep's materials library uses Rakic LD).
Peak found on a 0.05 nm grid with parabolic refinement; W = 2 x (red-side half-max point − peak)
at the low host; S = Δλ_peak/0.117 over the exact chord.

**Physics of the optimum.** The in-plane dipole resonance of a cylinder sits at ε_metal = −ε_host
(not −2ε_host as for a sphere), so even at n = 1.75 the resonance is at ~407 nm. Three monotone
pressures set the design:

1. *Metal*: silver everywhere. Gold's ε' = −3.06 condition lands at ~510 nm, deep in its
   interband region — broad, weak peaks; every gold row in the sweep loses to silver by ≥2x
   (the few gold rows with apparently huge S were window-edge artifacts with the "peak" pinned
   at the scan boundary).
2. *Host index*: FOM rises monotonically with n_low (S grows ~ 2n/|dε'/dλ| and the resonance
   red-shifts away from silver's interband absorption). The ceiling is the engine's hard host
   range: n_high = n_low + 0.117 ≤ 2.0 → n_low ≤ 1.883. I stopped at 1.75 (PVK, an actual
   listed matrix, and the top of the engine's already-evaluated host leg for silver) rather
   than ride n_high onto the hard limit 2.000 exactly, which risks an inclusive/exclusive
   range dispute and sits well outside the engine's recommended (≤1.8) operating band for a
   ~10% FOM gain (6.66 at n_low = 1.883, D = 22, vs 6.04 here).
3. *Diameter*: Q_sca/W rises with D while ohmic damping dominates, then radiative broadening
   takes over. At n = 1.75 the product S·Q_sca/W peaks at D = 25 nm (flat plateau 24–26 nm:
   FOM 6.00/6.04/6.03), with W = 57.5 nm and Q_sca = 3.23. D = 25 nm is inside the engine's
   recommended geometry band (20–250) though below the 30 nm end of the evaluated diameter
   leg — an interpolation in physics, a small extrapolation in evaluated territory, scored
   the same way per the brief.

**Run configuration.** Peaks at the two hosts: 407.2 and 419.8 nm; red-side half-max points:
436.0 and 451.7 nm. The 300–700 nm window contains both peaks and both red half-widths with
>200 nm of margin for any FDTD peak shift. Resolution 800 px/um puts 20 pixels across the 25 nm
diameter (requirement: ≥12; hard cap 1200; recommended cap 800 — this is why D < ~15 nm designs
were not pushed, and the FOM falls with shrinking D anyway: FOM(Ag, 15 nm, 1.75) ≈ 3.9).
PML 0.6 um exceeds a full in-medium wavelength at the red end of where the resonance lives;
monitor padding 0.5 um keeps the flux boxes out of the near field (>1 diameter ≈ 25 nm is
already enough; 0.5 um is comfortable and inside the recommended band).

**Sanity checks.** S ≈ 108 nm/RIU at ~410 nm matches the measured/computed sensitivity range of
small silver nanoparticle LSPR sensors (~100–200 nm/RIU in the blue). The quasistatic estimate
S = 2 n_h/|dε'/dλ| with Rakic Ag slope ≈ 0.033 nm⁻¹ near 407 nm gives ~105 nm/RIU — consistent.
Units: [nm/RIU]·[–]/[nm] = RIU⁻¹. Q_ext at peak = 6.28 with Q_sca = 3.23 (albedo ~0.51 for a
25 nm wire) is in the expected range for small silver structures where absorption and
scattering are comparable.

**Score summary (my closed-form evaluation of the submitted design):**
λ_peak(low) = 407.2 nm, λ_peak(high) = 419.8 nm → S = 107.6 nm/RIU; W = 57.5 nm;
Q_sca(peak, low) = 3.23; FOM = 107.6 × 3.23 / 57.5 = 6.04 RIU⁻¹ (quoted as 6.0).
