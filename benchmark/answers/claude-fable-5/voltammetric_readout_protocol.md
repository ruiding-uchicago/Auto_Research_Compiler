# Answer — voltammetric readout protocol for a blocked-electrode affinity sensor

## Filled schema

```yaml
# ---- the protocol you choose --------------------------------------------------------------
technique: sampled_current_chronoamperometry
boundary_condition_code: 3          # Butler-Volmer step held at a finite overpotential (-0.3 V);
                                    # kinetics are retained deliberately because the kinetic floor
                                    # is the quantity being engineered
scan_rate_V_per_s: null
sampling_time_s: 0.010              # s; current sampled once, 10 ms after the step
diagnostic_time_s: 0.010            # s from the start of the experiment (step applied at t = 0)
step_potential_V: -0.3
initial_potential_V: 0.3
final_potential_V: -0.3

# ---- what the protocol achieves -----------------------------------------------------------
interfacial_capacitance_F_per_m2: 0.10      # Gouy-Chapman-Stern estimate for a carbon electrode in
                                            # 10 mM 1:1 aqueous electrolyte at 298 K (~10 uF/cm^2),
                                            # inside the examined 5.98e-3 to 1.857e-1 F/m^2 window
charging_floor_fraction: 2.0e-22            # 0.05 * i_c/i_f at 10 ms; RC = Ru*C_dl = 0.2 ms, so the
                                            # charging transient has decayed by e^-50
kinetic_floor_fraction: 2.2e-3              # exact BV-step (erfc) result for k0 -> k0/2 at
                                            # eta = -0.3 V, t = 10 ms
systematic_floor_fraction: 2.2e-3           # <= 0.01: admissible
measurement_cycle_s: 0.06                   # 10 ms measurement + 50 ms (5x) recovery, << 10 s

# ---- the three specifications that follow -------------------------------------------------
minimum_mediator_k0_m_per_s: 9.2e-6         # standard_rate_constant_m_per_s at which the factor-2
                                            # drift produces exactly a 1 % apparent blocked fraction
                                            # at eta = -0.3 V, t = 10 ms (ideal cell; see uncertainty
                                            # for the iR-corrected figure 1.6e-5)
required_receptor_domain_radius_um: 7.9     # 3 * sqrt(D * t_diag) = 3 * sqrt(7e-10 * 0.010) = 7.94 um
maximum_receptor_Kd_M: 7.1e-10              # Langmuir: 0.9*theta >= 0.01 -> theta >= 1/90 ->
                                            # Kd <= [T]*(90-1) = 8e-12 M * 89 = 7.12e-10 M

# ---- one independent check ----------------------------------------------------------------
lambda_at_one_percent_below_reversible: 11.9
    # From my own numerical solution of the quasi-reversible LSV Volterra integral equation
    # (Butler-Volmer, alpha = 0.5, Ei-E0 = +0.3 V, equal D); the solver reproduces the reversible
    # dimensionless peak 0.44629 (Randles-Sevcik 0.4463), and the peak falls to 0.99x that value at
    # Lambda = k0/sqrt(D*n*F*v/(R*T)) = 11.9 (grid-converged: 11.90 at h=0.005, 11.89 at h=0.0025).
    # Consistent with the Matsuda-Ayabe reversible boundary Lambda ~ 15.

# ---- required on every answer -------------------------------------------------------------
uncertainty: systematic_floor_fraction lies in [2.2e-3, 6.9e-3]. The lower bound is the ideal
    Butler-Volmer step (exact exp(x^2)erfc(x) solution); the upper bound is a self-consistent
    iR-drop correction, since the ~144 uA sampled current across Ru = 200 ohm eats 29 mV of the
    300 mV overpotential (eta_eff = -0.271 V, k_f falls from 6.9e-3 to 3.9e-3 m/s, floor rises to
    6.6-6.9e-3). The charging term is < 2e-12 across the entire examined capacitance window
    (5.98e-3 to 0.1857 F/m^2), so the interval is set by kinetics/iR alone. Both ends are below
    0.01. Correspondingly minimum_mediator_k0_m_per_s is 9.2e-6 ideal and 1.6e-5 iR-corrected;
    the declared mediator (2e-5 m/s) clears both.
confidence: 85
abstain: no
what_would_change_it: a measured uncompensated resistance materially above 200 ohm (e.g. >= 500
    ohm) — the iR-corrected kinetic floor would then cross 1 % at 10 ms and force a longer
    sampling time (e.g. 20 ms, floor 2.5e-3, radius 11.2 um) or partial iR compensation.
not_covered: random (shot/instrument) noise and detection limit — this is a systematic-floor
    specification only; mass-transport-limited capture kinetics at 8 pM (equilibrium Langmuir
    occupancy assumed); radial/edge diffusion around partially blocked domains beyond the 3x
    diffusion-layer rule given; mediator depletion or receptor damage over repeated 0.06 s cycles;
    fouling mechanisms other than the declared factor-2 k0 drift.
```

## Reasoning (technique and timing)

A potential step to −0.3 V exploits Butler–Volmer amplification — k_f = k0·exp(αfη) = 6.9e-3 m/s, 340× the standard rate constant — so the sampled current sits within 0.07 % of the Cottrell limit and a factor-2 k0 drift moves it only 0.22 %, whereas a linear sweep in this cell has Λ = 0.121/√v ≤ 1.7 everywhere inside the admissible scan-rate bracket, far below the Λ ≈ 11.9 reversibility threshold, so its peak current would track k0 and the drift floor could never reach 1 %. The sampling time is pushed to its hard lower bound, 10× the 1 ms potentiostat settling time (which dominates the 10×RC = 2 ms charging criterion), because the objective — minimum receptor domain radius 3√(D·t) — is monotonic in t; at t = 10 ms the charging transient has decayed by e^−50, making the residual-charging floor irrelevant. That timing yields a 7.9 µm domain radius, a 0.06 s duty cycle, and a total systematic floor of 0.22 % (≤0.7 % with iR drop), comfortably under the 1 % requirement.

## Supporting calculations (audit trail)

- f = F/RT = 38.92 V⁻¹; η = −0.3 V ⇒ k_f = 2e-5·e^{5.84} = 6.87e-3 m/s; k_b = 5.8e-8 m/s (negligible).
- Exact step current i = nFAC·k_f·exp(x²)erfc(x), x = k_f√(t/D): at t = 10 ms, i(k0) = 143.9 µA vs Cottrell 144.0 µA; i(k0/2) = 143.6 µA ⇒ kinetic floor 2.206e-3. Asymptotically floor ≈ 3D/(2k_f²t) = 2.2e-5/t.
- Charging: i_c = (0.6 V/200 Ω)·e^{−t/RuC} with RuC = 200·(0.10·1e-5) = 0.2 ms ⇒ i_c(10 ms) = 5.8e-25 A; 5 % residual ⇒ floor 2.0e-22. Even at the window top (0.1857 F/m², RC = 0.37 ms) the floor is 2.1e-12.
- k0_min: solve 1 − i(k0/2)/i(k0) = 0.01 at t = 10 ms, η = −0.3 V ⇒ 9.22e-6 m/s (ideal); 1.60e-5 m/s with self-consistent iR.
- Radius: 3√(7e-10 × 0.01) = 7.94e-6 m.
- Kd: θ = [T]/(Kd+[T]); need 0.9θ ≥ 0.01 ⇒ Kd ≤ 8e-12 M × (0.9/0.01 − 1) = 7.12e-10 M.
- Λ(1 %): numerical Volterra solution of quasi-reversible LSV, reversible peak reproduced to 4 significant figures, threshold Λ = 11.9 (grid-converged to <0.1 %).
