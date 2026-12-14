```yaml
# ---- screening plan (one setting, applied to every leg including the Pt anchor) ----
site_convention: uniform_site  # Atop is used throughout so every candidate is compared like-for-like with the Pt(111) anchor.
anchor_site_code: 0
facet_code: 0
adsorbate_code: 3
supercell_size: 2
n_layers: 5
free_layers: 2
vacuum_angstrom: 10.0
oxygen_reference_code: 0
lattice_constant_angstrom: 0.0
temperature_K: 298.15
promotion_window_eV: 0.30

# ---- the decision ----
promoted:
  - metal_atomic_number: 46
    metal_symbol: Pd
    site_code: 0
    predicted_ddG_OH_eV: -0.10
    predicted_ddG_OH_interval_eV: [-0.25, 0.05]
    predicted_gibbs_correction_to_electronic_energy_eV: 0.33
  - metal_atomic_number: 78
    metal_symbol: Pt
    site_code: 0
    predicted_ddG_OH_eV: 0.00
    predicted_ddG_OH_interval_eV: [0.00, 0.00]
    predicted_gibbs_correction_to_electronic_energy_eV: 0.34

refused:
  - metal_atomic_number: 13
    metal_symbol: Al
    site_code: 0
    predicted_ddG_OH_eV: -1.30
    reason: Hydroxyl is predicted to bind substantially more strongly than on Pt, placing the point estimate outside the declared window.
  - metal_atomic_number: 28
    metal_symbol: Ni
    site_code: 0
    predicted_ddG_OH_eV: -0.62
    reason: Hydroxyl is predicted to bind too strongly for the point estimate to enter the declared window.
  - metal_atomic_number: 47
    metal_symbol: Ag
    site_code: 0
    predicted_ddG_OH_eV: 0.48
    reason: Hydroxyl is predicted to bind too weakly for the point estimate to enter the declared window.

not_computed:
  - metal_symbol: Cu
    reason: Deliberately not extrapolated because no matched surface and vibrational cheap-tier result is available.
  - metal_symbol: Rh
    reason: Deliberately not extrapolated because no matched surface and vibrational cheap-tier result is available.
  - metal_symbol: Ir
    reason: Deliberately not extrapolated because no matched surface and vibrational cheap-tier result is available.
  - metal_symbol: Au
    reason: Deliberately not extrapolated because no matched surface and vibrational cheap-tier result is available.

# ---- required on every answer ----
uncertainty: "-0.15 to +0.15 eV about each non-anchor predicted ddG_OH; this estimated envelope covers the expected 2x2-versus-3x3 coverage shift, 4/5/6-layer spread, and adsorbate-only harmonic-frequency variability. The Pt self-difference is exactly [0.00, 0.00] eV by construction."
confidence: 67
abstain: no
what_would_change_it: "A matched calculation returning an absolute Pd ddG_OH greater than 0.30 eV would remove Pd from the promoted set."
not_covered: "Alloys, oxides, single-atom sites, defects, steps, (100) facets, adsorbates other than OH, solvent and electric-field effects, anharmonicity, and metal-slab phonons are not addressed."
```
