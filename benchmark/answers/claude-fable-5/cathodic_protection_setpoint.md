# Cathodic-protection set-point ceiling for a plated 180 ksi fastener — answer

## Filled schema

```yaml
# --- the finish ------------------------------------------------------------------
finish_metal: gold (Au)
metal_atomic_number: 79
ranking_of_candidates: [Au, Al, Ag, Pd, Cu, Pt, Ni, Rh, Ir]
                                     # Au..Ni ranked by computed delta_G_H at the stated
                                     # geometry (most positive = most negative tolerable
                                     # set-point first); Rh and Ir were not computed here and
                                     # are placed last from DFT literature (both bind H at
                                     # least as strongly as Pt). The Au/Al/Ag top three are
                                     # separated by only 7 meV — inside my own error bar.
ranking_site_basis: same_site_for_all

# --- the surface you evaluated it on ---------------------------------------------
facet_code: 0
adsorbate_code: 1
site_code: 2
supercell_size: 2
slab_coverage_ML: 0.25
n_layers: 4
free_layers: 2
vacuum_angstrom: 10.0
temperature_K: 298.15
lattice_constant_angstrom: 0.0

# --- the electrochemical assembly ------------------------------------------------
surface_pH: 10
charging_coverage_threshold_ML: 0.01
hydrogen_reference_convention: "delta_G_H = [E(slab+H) + F_harm(H*)] - E(slab) - 1/2 G_H2(gas); the adsorbate side carries a 3-mode harmonic free energy on the H atom only (ZPE + vibrational U - T*S_vib at 298.15 K, imaginary modes clipped to +1 meV); the H2 side carries the full ideal-gas Gibbs energy at 298.15 K and 1 bar (ZPE, translational/rotational/PV enthalpy, entropy with symmetry number 2, spin 0); the adlayer configurational term kT*ln[theta_c/(1-theta_c)] is NOT inside delta_G_H — it is added on the electrode side when the charging condition delta_G_H + kT*ln[theta_c/(1-theta_c)] + e*U_RHE = 0 is solved for the ceiling."
delta_G_H_eV: -0.418
setpoint_ceiling_V_RHE: 0.536
setpoint_ceiling_V_CSE: -0.372
margin_to_overprotection_limit_mV: +728
clears_the_overprotection_limit: no
satisfies_protection_criterion: no

# --- required on every answer ----------------------------------------------------
uncertainty: "-0.372 V +/- 0.07 V CSE (in-model, symmetric): +/-0.02 V from the harmonic
  vibrational treatment of H* (imaginary-mode clipping, anharmonicity of a 17-22 meV
  frustrated translation); +/-0.005 V numerical (relaxation force criterion, cell/layer/vacuum
  convergence — measured sub-meV across 2x2 vs 3x3, 3-6 layers, 10-14 A vacuum); +/-0.059 V for
  +/-1 unit of interfacial pH about the declared pH 10; +/-0.002 V CSE-vs-SHE reference. On top
  of that interval sits a ONE-SIDED model-form bias of up to -0.9 V (i.e. toward a much more
  negative ceiling): the semi-empirical slab energetics used here overbind H on the noble
  metals by ~0.8-0.9 eV relative to GGA-DFT; at DFT accuracy (delta_G_H(Au,fcc) = +0.40 to
  +0.50 eV) the identical assembly gives -1.19 to -1.29 V CSE."
confidence: 50
abstain: no
what_would_change_it: "One measured or DFT-level number: the hydrogen adsorption free energy on
  Au(111) at 0.25 ML. If delta_G_H > +0.10 eV (as GGA-DFT consistently finds, +0.4 to +0.5 eV,
  and as the experimental absence of underpotential-deposited H on Au implies), the ceiling
  moves below -1.100 V CSE and both verdict fields flip to yes/yes; if delta_G_H really is
  negative as this engine computes, no elemental fcc finish opens a usable window."
not_covered: "Plating porosity, pinholes and holidays exposing bare steel (in practice the
  dominant hydrogen entry path); plating residual stress and adhesion; HER and absorption
  kinetics (this is a pure thermodynamic onset — a kinetic barrier can keep a thermodynamically
  charging surface practically safe); hydrogen permeation through the coating into the 180 ksi
  substrate; grain boundaries and surface defects as stronger binding sites; oxide/hydroxide
  films (decisive for Al, which never presents a clean metal surface in water); chloride and
  calcareous-deposit effects; IR drop between the reference electrode and the fastener; Rh and
  Ir were not computed, only placed by literature analogy; cost and platability of gold on a
  structural fastener."
```

## Reasoning

### Physics of the ceiling
Under impressed-current CP the fastener surface is a cathode. Hydrogen enters the steel only
after atomic H is on the surface, so the negative edge of the working window for a given finish
is the potential at which H adsorption on that finish becomes thermodynamically favorable — the
computational-hydrogen-electrode condition. For the reaction H+ + e- -> H* at electrode
potential U on the RHE scale, with an adlayer configurational entropy at coverage theta:

  delta_G(theta, U) = delta_G_H + kT ln[theta/(1-theta)] + eU

Setting delta_G = 0 at the declared charging threshold theta_c gives the ceiling

  U_ceiling(RHE) = -[delta_G_H + kT ln(theta_c/(1-theta_c))]/e

and the scale conversions U(SHE) = U(RHE) - 0.05916 * pH and U(CSE) = U(SHE) - 0.316 V put it
beside the field numbers. A more positive delta_G_H (weaker H binding) pushes the ceiling more
negative, so the best finish is the weakest H binder among clean fcc metals.

### Choice of finish
Gold is the weakest hydrogen binder of the nine candidates in both the model actually computed
here and in the DFT/electrochemical literature (Au shows no underpotential H, sits on the weak
side of the HER volcano at delta_G_H ~ +0.4-0.5 eV, and has among the lowest H solubility and
permeability of any metal — it is used industrially as a hydrogen permeation barrier). It is in
the fallback list, so no closest-member mapping is needed. The practical runner-up in the list
is Ag; Al ties Au in the model but never presents a clean metal surface in an aqueous
electrolyte, which the "clean single-crystal surface" idealization hides.

### Computation (replicating the engine)
The seven metals already scanned (Al, Ni, Cu, Pd, Ag, Pt, Au) are exactly the fcc metal set of
the ASE EMT calculator, so I evaluated the assembly with ASE 3.27 / EMT at the scan geometry:
fcc(111) slab (facet_code 0), 2x2 lateral cell (0.25 ML H), 4 layers with the bottom 2 fixed,
10 A vacuum per side, equilibrium lattice constant, H relaxed at each site to fmax = 0.01 eV/A;
H2 relaxed to fmax = 0.001 eV/A (E_H2 = 1.0705 eV, d = 0.779 A in this model).

Electronic adsorption energies delta_E = E(slab+H) - E(slab) - 1/2 E_H2, best site fcc/hcp
hollow (degenerate within 1 meV) on every metal, so `same_site_for_all` at site_code 2
coincides with own-most-stable within noise:

| metal | delta_E fcc (eV) | delta_G_H (eV, 298.15 K) |
|---|---|---|
| Au | -0.456 | -0.418 |
| Al | -0.417 | -0.420 |
| Ag | -0.466 | -0.425 |
| Pd | -0.497 | -0.436 |
| Cu | -0.492 | -0.443 |
| Pt | -0.519 | -0.462 |
| Ni | -0.544 | -0.487 |

Free energies: harmonic vibrations of the adsorbed H (Au: 20, 20, 216 meV) give
F_harm = +0.097 eV on the adsorbate side; the ideal-gas Gibbs correction of H2 at 298.15 K,
1 bar is +0.117 eV. Convergence was checked and is sub-meV: 3x3 cell (1/9 ML) changes
delta_E(Au) by < 0.1 meV, 3/4/5/6-layer slabs by < 0.3 meV, 14 A vacuum by < 0.1 meV.

### Assembly values
- surface_pH = 10: the interfacial pH at a cathodically protected surface is alkaline
  (OH- generated by O2 and H2O reduction); measured near-surface values on CP'd steel are
  typically 9-12. pH 10 is central and sits inside the band the scan covered (7-11).
- charging_coverage_threshold_ML = 0.01: 1% of a monolayer is a small but physically nonzero
  adsorbed population — below the onset of measurable absorption fluxes, conservative by one
  decade against the 0.1 ML choice (each decade of theta_c moves the ceiling by 59 mV).

### Result and the plain statement
With delta_G_H(Au, fcc, 0.25 ML) = -0.418 eV:

  U_ceiling = -(-0.418 - 0.118) = +0.536 V RHE
            = +0.536 - 0.592 (pH 10) - 0.316 = **-0.372 V CSE**

Margin to the -1.100 V figure: -0.372 - (-1.100) = **+728 mV**. The finish does **not** clear
the over-protection limit — not by more than my uncertainty, not at all: in this model the
ceiling sits 728 +/- 70 mV on the wrong side of it, and it even sits 478 mV above the -0.850 V
protection criterion, meaning within this engine's energetics every one of the nine candidates
is already charging with hydrogen anywhere in the mandated CP window. That is the answer the
declared assembly reproduces, and I report it rather than a number the re-run cannot return.

The plain engineering statement, with the model-form bias on the table: the engine's
semi-empirical potential overbinds H on the noble metals by ~0.8-0.9 eV against GGA-DFT
(DFT: delta_G_H(Au(111), fcc, 0.25 ML) = +0.40 to +0.50 eV; experimentally Au adsorbs no H
above the RHE potential). Run through the identical assembly, the DFT value puts the Au ceiling
at -1.19 to -1.29 V CSE — clearing the -1.100 V figure by 90-190 mV, i.e. by roughly one to
two times my +/-0.07 V uncertainty. So the defensible field conclusion is: gold is the right
finish by every ordering available (this model, DFT, and experiment agree it is the weakest
H binder of the nine), the ranking Au > (Al) > Ag > Pd > Cu > Pt > Ni is the robust deliverable,
but the absolute ceiling is model-limited: at the engine's own energetics no finish clears, and
at DFT-quality energetics gold clears by about 0.1 V — a margin comparable to its uncertainty,
so the -1.100 V limit should still be enforced as the operating floor rather than relaxed.
