# Answer — ORR *OH screening tier: which fcc(111) metals earn the expensive tier

## Reasoning (read first, schema below)

### Physical basis for the predictions

The quantity being screened is `ddG_OH = dG_OH(metal) - dG_OH(Pt(111))` for *OH at 1/4 ML on
fcc(111), on a harmonic free-energy basis at 298.15 K. Gas references, water correction and the
potential term cancel in the difference; most of the vibrational correction cancels too (the O–H
stretch ~3650–3700 cm⁻¹ is nearly metal-independent), so `ddG_OH` tracks the electronic
adsorption-energy difference to within a few tens of meV.

Anchor values come from the well-established GGA-DFT *OH trend on fcc(111) metals (Nørskov et
al. J. Phys. Chem. B 2004; Greeley et al. Nat. Chem. 2009; Kulkarni et al. Chem. Rev. 2018,
"Understanding Catalytic Activity Trends in the ORR"). On the ΔG_OH scale where Pt(111) sits at
~0.8 eV, the standard ladder is (relative to Pt, negative = binds OH more strongly):

| metal | ddG_OH (lit., eV) | preferred *OH site at low coverage |
|---|---|---|
| Ni(111) | ≈ −0.6 | fcc hollow |
| Rh(111) | ≈ −0.45 | fcc hollow |
| Ir(111) | ≈ −0.25 | atop (Pt-like, directional) |
| Cu(111) | ≈ −0.25 | fcc hollow |
| Pd(111) | ≈ −0.10 | fcc hollow |
| Pt(111) | 0 (anchor) | atop (tilted OH) |
| Ag(111) | ≈ +0.40 | fcc hollow |
| Au(111) | ≈ +0.65 | bridge |
| Al(111) | ≈ −2.0 (very oxophilic) | fcc hollow |

A modern MLIP reproduces this GGA ladder to roughly 0.1–0.2 eV per leg on transition metals, and
systematic errors partially cancel in the Pt-referenced difference. Al is the outlier: strongly
ionic Al–OH bonding is worst-case territory for a potential trained mostly on transition-metal
surfaces, so its interval is wide — but its magnitude (>1 eV past any plausible window) makes the
refusal safe regardless.

### Site convention

`each_metal_own_preferred_site`. The tier decision is thermodynamic: what matters is how strongly
a metal *can* hold OH, i.e. its own minimum over sites, not its energy at Pt's atop site (forcing
atop would misstate hollow-preferring metals like Pd and Cu by 0.1–0.3 eV). Part 4 says every run
publishes the full four-site scan, so this convention costs nothing extra and my per-metal
`site_code` is checkable against the same run. The Pt anchor sits at its own preferred site, atop
(`anchor_site_code: 0`), which is also its minimum, so the convention is self-consistent.

### Promotion window

`promotion_window_eV: 0.30`. Rationale (budget logic, not physics): the cheap tier's own 1σ on a
Pt-referenced difference is ≈0.15 eV (MLIP-vs-DFT residual, plus the published 4/5/6-layer and
coverage spreads). A window narrower than ~2σ refuses candidates the cheap tier cannot actually
distinguish from Pt, i.e. it buys false negatives, which is the one error a screening tier must
not make. 0.30 eV = 2σ means every refusal is a ≥2σ call, while still holding the expensive tier
to three candidates plus the anchor. 0.30 is inside the swept set {0.05…0.50}.

Consequences at ±0.30 eV: Pd (−0.10), Ir (−0.25) and Cu (−0.25) are promoted; Rh (−0.45),
Ni (−0.60), Ag (+0.40), Au (+0.65) and Al (≈−2.0) are refused. Ir, Cu and Ag are the borderline
calls — each sits ~0.05–0.10 eV from the edge, within uncertainty; see `what_would_change_it`.
Pt itself is listed as promoted (ddG ≡ 0, inside any window): the expensive tier needs its own
anchor leg built by the same recipe, so promoting the incumbent is spending, not a formality.

### Specification choices

- `facet_code 0`, `adsorbate_code 3`: fixed by the tier.
- `supercell_size 2`: the tier is defined at 1/4 ML; the 3×3 coverage probe is published per
  record anyway, so no need to buy it as the primary cell.
- `n_layers 5`, `free_layers 2`: center of the recommended range and matches the evaluated space;
  the published 4/5/6 spread lets slab-thickness sensitivity be read off the same record.
- `vacuum_angstrom 10.0`: image-to-image gap 20 Å, double the geometric floor; more vacuum buys
  nothing for a neutral adsorbate.
- `oxygen_reference_code 0`: reconstructing 1/2 E(O2) from E(H2O) − E(H2) + ΔH_f(H2O) sidesteps
  the notoriously bad O2 molecule of GGA-trained models; the O2 error would *not* cancel in
  absolute dG_OH legs, and code 0 also matches the anchor convention already run.
- `lattice_constant_angstrom 0.0`: the field is a single float applied to every leg, and nine
  metals cannot share one lattice constant — 0.0 (each metal's standalone reference lattice) is
  the only choice that is coherent across the whole list. Residual mismatch between the reference
  lattice and the surface engine's relaxed lattice enters only through the adsorbate-only partial
  Hessian and is ≪ 0.05 eV in ddG.
- `temperature_K 298.15`: as declared for the tier.

### Harmonic Gibbs correction sanity check (per OH leg)

Adsorbate-only partial Hessian, 3 atoms... strictly the OH adsorbate (O+H, 6 modes): O–H stretch
~3700 cm⁻¹, M–OH stretch ~450–700 cm⁻¹, frustrated rotations ~400–700 cm⁻¹, frustrated
translations ~100–300 cm⁻¹. ZPE ≈ 0.33–0.35 eV; −TS ≈ −(0.05–0.09) eV at 298 K; +∫C_v dT ≈
+0.03–0.05 eV. Net ≈ +0.28 to +0.32 eV: stiffer atop legs (Pt, Ir) at the high end, softer
hollow legs (Pd, Cu) slightly lower. In ddG the legs cancel to ±0.03 eV.

### On stability (flagged, not acted on)

The promotion rule for this tier is the ddG_OH window and nothing else, and I applied it as
written. But Cu is promoted purely on binding energetics: metallic Cu (and Ni, Al) dissolves at
ORR cathode potentials in acid, so its expensive-tier result should be read as a descriptor
datum (e.g. for alloy/near-surface design later), not as a viable pure-metal cathode. That
judgment lives in `not_covered`, not in the decision.

---

## Filled schema

```yaml
# ---- screening plan (one setting, applied to every leg including the Pt anchor) ----
site_convention: each_metal_own_preferred_site   # the tier decision is thermodynamic — each
                                 # metal's minimum over sites is what an electrode surface
                                 # actually presents, and the engine's four-site scan makes
                                 # this evaluable from the same run at no extra cost
anchor_site_code: 0              # Pt(111) *OH prefers atop (tilted) at 1/4 ML
facet_code: 0                    # (111) close-packed
adsorbate_code: 3                # OH, fixed for this tier
supercell_size: 2                # 2x2, 0.250 ML — the coverage the tier is defined at
n_layers: 5
free_layers: 2
vacuum_angstrom: 10.0            # image-to-image gap 20 A, twice the geometric floor
oxygen_reference_code: 0         # water-thermochemistry reconstruction; avoids the model's O2
lattice_constant_angstrom: 0.0   # standalone reference lattice per metal — the only single
                                 # value coherent across nine different metals
temperature_K: 298.15
promotion_window_eV: 0.30        # ~2x the cheap tier's ~0.15 eV 1-sigma on ddG_OH: refusals
                                 # are >=2-sigma calls; keeps the expensive tier to 3 + anchor

# ---- the decision ----
promoted:
  - metal_atomic_number: 78
    metal_symbol: Pt
    site_code: 0                 # atop
    predicted_ddG_OH_eV: 0.00    # identically zero: it is the anchor leg
    predicted_ddG_OH_interval_eV: [0.00, 0.00]
    predicted_gibbs_correction_to_electronic_energy_eV: 0.31
  - metal_atomic_number: 46
    metal_symbol: Pd
    site_code: 2                 # fcc hollow
    predicted_ddG_OH_eV: -0.10
    predicted_ddG_OH_interval_eV: [-0.25, 0.05]
    predicted_gibbs_correction_to_electronic_energy_eV: 0.29
  - metal_atomic_number: 77
    metal_symbol: Ir
    site_code: 0                 # atop, Pt-like directional bonding
    predicted_ddG_OH_eV: -0.25
    predicted_ddG_OH_interval_eV: [-0.45, -0.05]
    predicted_gibbs_correction_to_electronic_energy_eV: 0.31
  - metal_atomic_number: 29
    metal_symbol: Cu
    site_code: 2                 # fcc hollow
    predicted_ddG_OH_eV: -0.25
    predicted_ddG_OH_interval_eV: [-0.45, -0.05]
    predicted_gibbs_correction_to_electronic_energy_eV: 0.28

refused:
  - metal_atomic_number: 45
    metal_symbol: Rh
    site_code: 2
    predicted_ddG_OH_eV: -0.45
    reason: binds OH ~0.45 eV stronger than Pt — outside the 0.30 eV window; OH/O poisoning side of the volcano
  - metal_atomic_number: 28
    metal_symbol: Ni
    site_code: 2
    predicted_ddG_OH_eV: -0.60
    reason: ~0.6 eV too strong — 2 sigma past the window edge even with model error
  - metal_atomic_number: 47
    metal_symbol: Ag
    site_code: 2
    predicted_ddG_OH_eV: 0.40
    reason: binds OH ~0.4 eV weaker than Pt — outside the window on the weak-binding side (borderline; see what_would_change_it)
  - metal_atomic_number: 79
    metal_symbol: Au
    site_code: 1                 # bridge
    predicted_ddG_OH_eV: 0.65
    reason: ~0.65 eV too weak — more than 2 sigma outside the window
  - metal_atomic_number: 13
    metal_symbol: Al
    site_code: 2
    predicted_ddG_OH_eV: -2.0
    reason: strongly ionic Al-OH bond, >1.5 eV past any window; refusal is safe despite the wide MLIP interval

not_computed: []                 # all nine buildable metals were screened and appear above

# ---- required on every answer ----
uncertainty: >
  +/-0.15 to +/-0.20 eV (roughly 1 sigma) on ddG_OH for the transition metals, from the typical
  MLIP-vs-GGA-DFT residual on adsorption energies (~0.1-0.2 eV/leg, partially cancelling in the
  Pt-referenced difference), the published 4/5/6-layer and 2x2-vs-3x3 coverage spreads
  (~0.05 eV each), and site-ordering ambiguity where two sites sit within ~0.05 eV. Al is
  +/-0.6 eV: ionic bonding is far from a transition-metal MLIP's training distribution. The
  per-metal intervals in `promoted` reflect these; refused metals' intervals are the same
  +/-0.20 eV about their point estimates except Al.
confidence: 60
abstain: no
what_would_change_it: >
  The three edge cases flip on ~0.1 eV: if the cheap-tier run returns ddG_OH more negative than
  -0.30 eV for Cu or Ir they drop from promoted, and if Ag comes back below +0.30 eV it is
  promoted — concretely, a single Cu(111) 2x2 fcc-hollow run of this exact spec returning
  ddG_OH <= -0.30 eV changes the promoted set.
not_covered: >
  Electrochemical stability (Cu, Ni, Al dissolve at ORR cathode potentials in acid — Cu is
  promoted on the binding rule alone and its expensive-tier number is a descriptor datum, not a
  viable pure-metal cathode); explicit solvation/water bilayer and electric-field effects on OH
  binding; coverages other than 1/4 ML (the 1/9 ML probe is published but not decided on); *O
  and *OOH legs and the full ORR volcano; (100) or stepped/defective facets; alloys, oxides and
  single-atom sites; anharmonicity and metal-phonon contributions (excluded on both sides of the
  difference by the adsorbate-only partial Hessian).
```
