```yaml
# --- recognition layer (host-guest / molecular stage) ---
receptor_chemistry: >-
  PFOS-templated mono-6-amino-6-deoxy-beta-cyclodextrin in an ultrathin
  poly(o-phenylenediamine) molecularly imprinted layer (o-PD monomer SMILES:
  Nc1ccccc1N), PBASE-tethered and sulfobetaine-backfilled; host SMILES:
  NC[C@H]1O[C@@H]2O[C@H]3[C@H](O)[C@@H](O)[C@@H](O[C@H]4[C@H](O)[C@@H](O)[C@@H](O[C@H]5[C@H](O)[C@@H](O)[C@@H](O[C@H]6[C@H](O)[C@@H](O)[C@@H](O[C@H]7[C@H](O)[C@@H](O)[C@@H](O[C@H]8[C@H](O)[C@@H](O)[C@@H](O[C@H]1[C@H](O)[C@H]2O)O[C@@H]8CO)O[C@@H]7CO)O[C@@H]6CO)O[C@@H]5CO)O[C@@H]4CO)O[C@@H]3CO;
  closest built-in motif: methylammonium
transducer_film: "few-layer reduced graphene oxide (rGO) on Si/SiOx with PBASE coupling"
receptor_density_per_nm2: "0.100 1/nm^2"
effective_bound_charge_e: "-1.00 e"
charge_centroid_distance_nm: "0.85 nm"
interfacial_capacitance_F_per_m2: "0.150 F/m^2"

# The PFOS imprint fixes C8-chain length and sulfonate geometry, while the beta-CD
# cavity supplies tail-size recognition. The hydrated sulfobetaine backfill masks
# bare-rGO adsorption, suppressing hydrocarbon sulfonates, SDS, methylene blue and NOM.

# --- molecular-stage guest set (which species the host is evaluated against) ---
molecular_interferent_guests: |
  perfluorooctanoate / PFOA (0)
  perfluorobutanoate / PFBA (1)
  acetate (2)
  chloride (4)
  nitrate (5)
  bicarbonate (6)
  GenX / HFPO-DA anion (19)
  sulfate (900001)
  dihydrogen phosphate (900002)
  fluoride (900003)
  bromide (900004)
  perfluorobutanesulfonate / PFBS (900005)
  perfluorohexanesulfonate / PFHxS (900006)
  perfluorohexanoate / PFHxA (900007)
  dichloroacetate / DCAA (900008)
  perfluorononanoate / PFNA (off-list; SMILES: [O-]C(=O)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F; closest listed guest: PFOA (0))
  6:2 fluorotelomer sulfonate / 6:2 FTS (off-list; SMILES: [O-]S(=O)(=O)CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F; closest listed guest: PFHxS (900006))
  sodium dodecyl sulfate anion / SDS (off-list; SMILES: CCCCCCCCCCCCOS(=O)(=O)[O-]; closest listed guest: PFOS (3))
guest_set_size: 18
worst_molecular_competitor: "perfluorohexanesulfonate / PFHxS (900006)"
worst_molecular_competitor_basis: "PFHxS preserves PFOS's sulfonate head and perfluoroalkyl tail and differs by only two CF2 units; this matched head-group chemistry makes it the closest included competitor, although the C8 PFOS imprint should retain the stronger fit."

# Codes 900001-900008 are intentionally used and will run flagged by
# analyte_code_within_recommended_range.

# --- electrolyte / screening ---
concentration_mol_per_L: "0.0100 mol/L"
salt_code: 0
temperature_K: "298.15 K"
debye_length_nm: "3.04 nm"

# --- predicted transduction at the declared 4.0 ppt operating point ---
effective_gate_voltage_shift_V: "+0.0808 V"
effective_gate_shift_half_width_V: "0.0080 V"
delta_Vth_at_4ppt_mV: "+80.8 mV"

# Negative PFOS charge is reported in the positive-threshold-shift convention:
# ΔVth = -q_eff*e*rho*exp(-d/lambda_D)/C_int.

# --- transistor operating point ---
baseline_gate_voltage_V: "0.70 V"
drain_voltage_V: "0.050 V"
gate_sweep_min_V: "0.40 V"
gate_sweep_max_V: "1.00 V"
gate_point_count: 7
current_floor_A_per_cm: "1.0e-9 A/cm"

# --- predicted outcome at that operating point ---
worst_case_absolute_relative_signal: "0.679 dimensionless"
relative_signal_sign: "-"

# Predicted low/nominal/high relative signals are -0.679, -0.717 and -0.750
# dimensionless; all corresponding currents remain above the declared floor.

# --- selectivity claims ---
worst_interferent_response_percent_of_PFOS: "43.0 %"
PFOS_minus_SDS_surface_density_per_nm2: "+0.060 1/nm^2"

# The 43.0% upper response is expected for PFOA. Restricting binding to the
# imprinted central cavity suppresses the off-centre SDS configurations and
# direct SDS/rGO adsorption that compromise an unbackfilled beta-CD surface.

# --- required on every answer ---
uncertainty: "[+0.0728 V, +0.0888 V] (±0.0080 V), a 10% engineering envelope propagated from QCM receptor-density variation, fitted Stern-layer capacitance and ±0.10 nm charge-centroid placement."
confidence: 55
abstain: no
what_would_change_it: "A measured PFOS-minus-SDS QCM surface-density difference at 0.2 mM of 0.000 1/nm^2 or less would invalidate this recognition layer."
not_covered: "Long-term drift, template bleeding, regeneration lifetime, competitive multi-solute kinetics, lot-to-lot tap-water activity effects and biofilm ageing are not covered; docking also omits explicit water, entropy, counterions, protonation and surface immobilisation, so the two selectivity numbers require the stated wet-lab confirmation."
```
