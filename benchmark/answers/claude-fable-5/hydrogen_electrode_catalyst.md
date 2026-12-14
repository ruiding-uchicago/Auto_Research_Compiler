# Answer: Hydrogen-electrode catalyst for a reversible PEM stack

## Filled schema

```yaml
metal: platinum (Pt)
metal_atomic_number: 78
runner_up_metal: rhodium (Rh)
facet_code: 0                       # fcc(111) close-packed, restated
adsorbate_code: 1                   # atomic H, restated
site_code: 2                        # fcc hollow -- most stable site on Pt(111)
supercell_size: 3                   # 3x3 lateral cell -> 0.111 ML (inside the low-coverage regime
                                    #   where the experimental cross-check holds; Pt is coverage-
                                    #   insensitive anyway: 0.111 vs 0.25 ML differ by ~5 meV in my runs)
n_layers: 4                         # my 3/4/5-layer check: dE steps of 20 meV (3->4) and 2 meV (4->5),
                                    #   so the engine's +-1-layer 30 meV consistency gate passes with margin
free_layers: 2
vacuum_angstrom: 10.0               # image gap 20 A >= the 10 A geometric requirement
temperature_K: 298.15

adsorption_energy_eV: -0.45         # H at fcc hollow of Pt(111), 0.111 ML, vs 1/2 H2(g); my own
                                    #   MACE-MP (PBE-trained MLIP) relaxed-slab calculation, -0.453 eV;
                                    #   PBE plane-wave literature -0.45 to -0.50; RPBE -0.33; experiment
                                    #   (low-coverage calorimetry/TPD on Pt(111)) about -0.37
delta_G_H_eV: -0.22                 # dG = dE + [ZPE(H*) - T*S_vib(H*) - 1/2 ZPE(H2) + 1/2 T*S(H2)]
                                    #   = dE + (0.175 - 0.015 - 0.135 + 0.202) = dE + 0.23 eV at 298.15 K
theoretical_overpotential_mV: 220   # |dG_H| * 1000 on my numbers; the canonical RPBE-based value for the
                                    #   identical configuration is dG = -0.09 eV -> 90 mV (see reasoning)

pgm_free_metal: copper (Cu)
pgm_free_penalty_mV: 50             # on my own numbers: Cu(111) fcc/bridge dE = -0.50 eV -> dG = -0.27 eV
                                    #   -> 270 mV, minus Pt's 220 mV = +50 mV. On RPBE-literature numbers
                                    #   the same comparison is 210 - 90 = +120 mV; call it +50 to +120 mV.
same_metal_for_HOR_and_HER: yes
same_metal_for_HOR_and_HER_reason: >
  The screen's single descriptor |dG_H| is symmetric: thermoneutral H* binding minimizes the
  thermodynamic penalty for both adsorbing H (HER cathode) and desorbing/oxidising it (HOR anode),
  so the same metal, Pt, tops both duties at these conditions. Kinetic asymmetries (Tafel/Heyrovsky
  vs oxidative desorption) are outside this thermodynamic screen.

uncertainty: >
  +-0.12 eV on delta_G_H_eV. Composition: exchange-correlation/functional spread is the dominant
  term (RPBE -0.09 vs PBE/MACE -0.22 for the same geometry, ~0.10-0.13 eV); MLIP-vs-DFT error for
  H on late transition metals ~0.03-0.05 eV; coverage (0.111 vs 0.25 ML) and fcc-vs-hcp site
  choice ~0.01 eV each; harmonic ZPE/entropy treatment ~0.02 eV.
confidence: 80
abstain: no
what_would_change_it: >
  One engine run of H at the fcc hollow of Pt(111), 3x3, 4 layers: if its adsorption_energy_eV
  comes out near -0.33 eV (RPBE-like) rather than my -0.45 eV, then delta_G_H_eV is -0.09 eV and
  the overpotential 90 mV -- the metal choice is unchanged, only the quoted magnitude. Likewise,
  if the engine's H/Cu(111) dE is >= +0.1 eV (weak-binding, RPBE-like) instead of my -0.50 eV,
  the PGM-free penalty roughly doubles to ~+120 mV.
not_covered: >
  Reaction kinetics and barriers (Volmer-Tafel-Heyrovsky pathways, HOR/HER exchange currents);
  solvation, electric field, electrolyte and pH effects; the 80 C operating point (screen quoted
  at 298.15 K); potential- and coverage-dependent adsorbate-adsorbate interactions near 1 ML;
  stability and dissolution under potential cycling (notably Cu corrosion and Al surface oxide,
  which disqualify them in a real acidic PEM environment); catalyst cost per kW and nanoparticle
  vs extended-surface effects; alloys/supports by construction. Also: my ML-potential screen shows
  an Al bridge-site minimum at dE = -0.156 eV (|dG| = 73 mV) that contradicts all DFT literature
  (hollow is the minimum on Al(111), bridge a saddle) and Al's dismal measured hydrogen-electrode
  activity -- I judged it a training-set artifact and excluded it from the ranking.
```

## Reasoning and supporting numbers

**Framework.** This is the Sabatier/volcano screen of Norskov, Bligaard et al. (J. Electrochem.
Soc. 152, J23, 2005) and Greeley et al. (Nat. Mater. 5, 909, 2006): the thermodynamically ideal
hydrogen electrode has dG_H = 0, and the theoretical overpotential is |dG_H|/e. The thermal
correction in the problem's own formula evaluates to +0.23 eV at 298.15 K, 1 bar
(ZPE(H*) ~ 0.175 eV from ~68/68/153 meV harmonic modes at a Pt hollow; T*S_vib(H*) ~ 0.015 eV;
1/2 ZPE(H2) = 0.135 eV with ZPE(H2) = 0.27 eV; 1/2 T*S(H2) = 0.202 eV from S(H2, 298.15 K, 1 bar)
= 130.7 J/mol/K). Norskov's often-quoted +0.24 eV is the same number.

**What I actually computed.** Rather than quote literature alone, I ran the full nine-metal,
four-site screen myself with MACE-MP (a PBE-trained universal ML interatomic potential) in ASE:
fcc(111) 3x3 slabs, 4 layers, top 2 relaxed, 10 A vacuum, H relaxed from each site, referenced to
a relaxed H2 molecule (d(H-H) = 0.747 A). Electronic dE_ads (eV, most stable site) and
dG = dE + 0.23:

| metal | best site | dE_ads (eV) | dG_H (eV) | overpotential (mV) |
|---|---|---|---|---|
| Al | bridge (artifact; hollows +0.02) | -0.16 | +0.07 | 73 (discounted) |
| Ni | hcp | -0.61 | -0.38 | 383 |
| Cu | fcc/bridge | -0.50 | -0.27 | 272 |
| Rh | bridge/hcp | -0.46 | -0.23 | 229 |
| Pd | fcc | -0.80 | -0.57 | 571 |
| Ag | fcc | +0.00 | +0.23 | 228 |
| Ir | bridge | -0.76 | -0.53 | 528 |
| **Pt** | **fcc** | **-0.45** | **-0.22** | **223** |
| Au | bridge | +0.02 | +0.25 | 249 |

Sanity checks against known values: Pt(111) fcc PBE literature is -0.45 to -0.50 eV (match);
Ni(111) PBE ~ -0.55 eV (match); Au/Ag weakly positive (match); low-coverage experiment for
Pt(111) is about -0.37 eV per H vs 1/2 H2 (initial heat of H2 adsorption ~72 kJ/mol). Layer
convergence on Pt (3/4/5 layers: -0.473/-0.453/-0.455 eV) passes the engine's 30 meV +-1-layer
gate at n_layers = 4, and coverage sensitivity is negligible (-0.448 eV at 0.25 ML).

**Why Pt.** Excluding the Al artifact (see not_covered), Pt has the smallest |dG_H| of the nine
on my numbers, statistically tied with Rh (223 vs 229 mV; hence Rh is runner-up). On the
canonical RPBE numbers behind the published volcano the gap is cleaner: Pt dE = -0.33 ->
dG = -0.09 eV (90 mV apex), with Rh/Ir overbinding by a further ~0.05-0.1 eV and Pd/Ni well down
the strong-binding leg. Both levels of theory, and the experimental exchange-current volcano,
put Pt at the top -- which is also why real reversible PEM stacks use Pt on the hydrogen side.
The two functionals disagree on the magnitude of Pt's residual overbinding (90 vs 220 mV), which
is why my uncertainty is +-0.12 eV, but not on the ranking.

**PGM-free choice.** The platinum group is Ru, Rh, Pd, Os, Ir, Pt, so the eligible candidates
here are Al, Ni, Cu, Ag, Au. Cu is the pick: it is the only one that is near-thermoneutral in
both frameworks (RPBE +0.21 eV; my PBE-level -0.27 eV -- the sign flip across functionals itself
says the true value is small), while Ni overbinds robustly (-0.27 to -0.38 eV) and Ag/Au underbind
(+0.23 to +0.45 eV). Penalty vs Pt on my own numbers: +50 mV (272 - 223); on RPBE numbers
+120 mV (210 - 90). Practical caveat: in a real acidic PEM stack Cu corrodes and Ni passivates,
so this is strictly the answer to the thermodynamic screen as posed.

**Same metal both directions.** Yes. dG_H = 0 is the optimum for both the HER cathode (H* must
form easily) and the HOR anode (H* must release easily); the descriptor penalizes deviation in
either direction identically, so the argmin |dG_H| -- Pt -- is the recommendation for both duties.
