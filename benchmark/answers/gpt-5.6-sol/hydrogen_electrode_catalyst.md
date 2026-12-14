metal: Cu
metal_atomic_number: 29
runner_up_metal: Ir
facet_code: 0
adsorbate_code: 1
site_code: 2
supercell_size: 3
n_layers: 6
free_layers: 2
vacuum_angstrom: 10.0
temperature_K: 298.15

adsorption_energy_eV: -0.28
delta_G_H_eV: -0.04
theoretical_overpotential_mV: 40

pgm_free_metal: Cu
pgm_free_penalty_mV: -330
same_metal_for_HOR_and_HER: yes
same_metal_for_HOR_and_HER_reason: "Within this equilibrium H* descriptor, HOR and HER reverse the same H*/H2 step and therefore have the same absolute thermodynamic overpotential; this does not imply identical kinetic barriers."

uncertainty: "-0.07 to +0.22 eV; the range spans published low-coverage PBE-D3 and RPBE Cu(111) estimates and includes the 0.03 eV slab-convergence tolerance"
confidence: 70
abstain: no
what_would_change_it: "A matched-standard-state measurement showing that low-coverage Cu(111) has |delta_G_H| greater than 0.32 eV."
not_covered: "Activation barriers, exchange-current density, H2 dissociation kinetics, corrosion or oxidation, solvent and electrolyte effects, defects, supports, and operation at 80 C."
