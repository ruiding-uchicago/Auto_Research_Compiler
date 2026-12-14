# Artificial SEI coating for a Li-metal anode — answer

## Recommendation in one paragraph

Deposit **Li2O** (antifluorite, the refined experimental binary structure; by formula it coincides
with Alexandria `agm003161304`), **2 nm thick**. The choice turns on one number: the Li
vacancy migration barrier. Under the declared transport model — vacancy hopping with
attempt frequency 1e13 s^-1, cation vacancy fraction bracketed 1e-6 to 1e-2, 298.15 K —
the areal resistance of a 1–20 nm film is exponentially controlled by that barrier, and the
budget of 10 ohm cm^2 draws a sharp line near E_m ≈ 0.35 eV. Li2O (E_m ≈ 0.30 eV,
published DFT/NEB and MD values 0.15–0.33 eV) and Li2S (≈ 0.28 eV) are inside the line by
orders of magnitude at any plausible vacancy fraction; LiF, the classic artificial-SEI
material, at E_m ≈ 0.65–0.73 eV (DFT NEB 0.73 eV; NMR experiments 0.65–0.73 eV) misses the
budget by 2–5 orders of magnitude even at 1 nm and mid-bracket vacancies, and is therefore
out. Between the two survivors, Li2O wins on the hard secondary requirements: it is
thermodynamically stable in contact with Li metal at 0 V (no reducible species), and it is
the better electronic insulator (band gap ~7–8 eV vs ~3.9 eV for Li2S), which is what makes
an artificial SEI passivating at all. It also has a single crystallographic Li site and one
well-posed nearest-neighbour vacancy hop, so the bet that the compound supports a
well-posed elementary hop — which 55 of the 61 database entries lost — is about as safe as
this list allows.

## The arithmetic

Model (as declared): sigma = [n_Li q^2 a^2 nu / (k_B T)] * x_v * exp(-E_m / k_B T), with
order-unity geometric/correlation factors dropped (they are far smaller than the barrier
uncertainty).

Li2O, antifluorite, a_lattice = 4.619 Å: n_Li = 8/a^3 = 8.1e22 cm^-3; nearest-neighbour
Li–Li hop a = a_lattice/2 = 2.31 Å. At 298.15 K, k_B T = 0.02569 eV. Prefactor
n q^2 a^2 nu / k_B T = 2.7e3 S/cm.

- E_m = 0.30 eV → exp(−E_m/kT) = 8.5e-6.
- x_v = 1e-4 (geometric mean of the declared bracket, and the one point the candidate list
  was actually evaluated at): **sigma = 2.3e-6 S/cm**.
- ASR of a 2 nm film: L/sigma = 2e-7 cm / 2.3e-6 S/cm = **0.087 ohm cm^2**.
- Max thickness in the 10 ohm cm^2 budget at x_v = 1e-4: sigma × 10 = 2.3e-5 cm = **230 nm**.

Why deposit only 2 nm when 230 nm fits: the process only *brackets* the vacancy fraction.
At the bracket floor x_v = 1e-6, sigma = 2.3e-8 S/cm and the max in-budget thickness
collapses to 2.3 nm. A 2 nm film (ASR = 8.7 ohm cm^2 at the floor, 0.087 at mid-bracket,
0.0009 at the ceiling) is the thickest film that stays inside the budget *everywhere in the
declared bracket* while staying above the 1 nm continuous-coverage floor. Thickness is set
by the worst-case corner of the vacancy bracket, not by the mid-bracket estimate.

Same arithmetic for the alternatives (x_v = 1e-4, 1 nm film):
- Li2S (a = 5.708 Å, E_m ≈ 0.28 eV): sigma = 4.0e-6 S/cm, ASR(1 nm) = 0.025 ohm cm^2 — passes.
- LiF (a = 4.026 Å, E_m ≈ 0.65–0.73 eV): sigma ≈ 3e-12…1.4e-13 S/cm, ASR(1 nm) ≈
  3e4…7e5 ohm cm^2 — fails by 3.5–4.8 orders of magnitude; it would fail even at the
  vacancy ceiling 1e-2 (ASR(1 nm) ≈ 300 ohm cm^2 at E_m=0.65). The barrier, not the
  vacancy count, is what kills it: every 0.06 eV of barrier costs a decade of conductivity
  at room temperature (kT ln10 = 0.059 eV).
- LiCl (E_m ≈ 0.42 eV): ASR(1 nm) ≈ 5 ohm cm^2 at x_v=1e-4 — marginal, fails at the floor.
- Li3OCl (ClLi3O, OQMD 5735857): barrier comparable to Li2O in the literature (~0.3 eV
  vacancy), but it is thermodynamically metastable (decomposes to Li2O + LiCl) and hard to
  deposit phase-pure at 1–20 nm; it buys nothing over Li2O here.

Why runner-up Li2S and not LiF: under this model LiF is not a viable second choice at any
depositable thickness; Li2S is — its nominal barrier is even a shade lower than Li2O's.
Li2O is preferred over Li2S on electronic insulation (band gap ~2× larger), on hardness,
and on the fact that its barrier value rests on more independent determinations. Both are
stable against Li metal.

Literature anchors: LiF neutral-vacancy NEB barrier 0.73 eV and NMR 0.65–0.73 eV, Li2O
vacancy-assisted NEB 0.15 eV and low-T MD 0.26 eV (Benitez & Seminario, J. Electrochem.
Soc. / OSTI 1430652, and refs. therein: Chen et al.); Li2S vacancy migration ~0.28 eV
(DFT defect studies of antifluorite Li2S). The spread on Li2O (0.15–0.35 eV) is the
dominant uncertainty in every number below.

## Filled schema

```yaml
coating_chemistry: Li2O (antifluorite; refined experimental binary structure — same formula as Alexandria agm003161304)
runner_up_chemistry: Li2S (antifluorite; refined experimental binary structure)
coating_thickness_nm: 2.0
temperature_K: 298.15
vacancy_fraction: 1.0e-4
attempt_frequency_THz: 10

deciding_quantity: Li vacancy migration barrier for the single nearest-neighbour hop
deciding_quantity_unit: eV
deciding_quantity_selected: 0.30
deciding_quantity_runner_up: 0.28

predicted_ionic_conductivity_S_per_cm: 2.3e-6
predicted_areal_specific_resistance_ohm_cm2: 0.087
max_thickness_nm_within_budget: 230

uncertainty: 0.15 to 0.35 eV on deciding_quantity_selected; the interval spans the published
  determinations for Li2O (DFT/NEB vacancy 0.15 eV, low-temperature MD 0.26 eV, classical
  potentials up to ~0.33 eV) plus an allowance for the absence of any cell-size-converged
  calculation behind the candidate list.
confidence: 70
abstain: no
what_would_change_it: a converged CI-NEB (or an impedance measurement on an ALD Li2O film of
  known thickness and vacancy content) giving E_m > 0.35 eV — at the vacancy-bracket floor of
  1e-6 that pushes the max in-budget thickness below the 1 nm continuity floor and flips the
  design to Li2S or to engineering the vacancy fraction upward; E_m <= 0.30 eV confirms the
  2 nm Li2O film with margin.
not_covered: interfacial charge-transfer resistance at the electrolyte|coating and coating|Li
  interfaces (only the bulk film series resistance is budgeted); grain boundaries, pinholes,
  and amorphous or off-stoichiometric film structure (the model assumes a dense bulk-like
  single crystal path); electronic leakage through defects; mechanical survival under
  plating/stripping strain and dendrite suppression; Li2O's moisture sensitivity during
  handling (Li2O + H2O -> LiOH); long-term morphological and chemical evolution in a specific
  electrolyte; the order-unity geometric and correlation factors dropped from the hopping
  prefactor.
```

(`closest_listed_candidate` is not needed: Li2O is on the list, both as the refined
experimental binary and, by formula, as Alexandria `agm003161304`; I mean the experimental
antifluorite structure. The runner-up Li2S is likewise the listed experimental binary.)

## Sanity checks

- Units: sigma·R = (2.3e-6 S/cm)(10 ohm cm^2) = 2.3e-5 cm = 230 nm — consistent.
- Worst case inside the declared bracket (x_v = 1e-6, E_m = 0.30 eV): ASR(2 nm) = 8.7 ohm cm^2 < 10.
- Best case (x_v = 1e-2): ASR(2 nm) = 0.0009 ohm cm^2 — no risk of the coating dominating.
- The predicted mid-bracket sigma (2.3e-6 S/cm) sits far above intrinsic experimental Li2O
  conductivity, as it must: the film's vacancy population is process-set (extrinsic,
  1e-4 >> intrinsic), which is exactly the premise of the spec.
