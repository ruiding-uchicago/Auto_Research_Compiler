```yaml
# ---- the protocol you choose --------------------------------------------------------------
technique: sampled_current_chronoamperometry
boundary_condition_code: 3          # dimensionless integer
scan_rate_V_per_s: null
sampling_time_s: 0.0100              # s
diagnostic_time_s: 0.0100            # s
step_potential_V: -0.300             # V
initial_potential_V: 0.300           # V
final_potential_V: -0.300            # V

# ---- what the protocol achieves -----------------------------------------------------------
interfacial_capacitance_F_per_m2: 0.100  # F/m^2; 10 uF/cm^2 nominal aqueous-carbon design value within the supplied shelf
charging_floor_fraction: 2.01e-22        # dimensionless
kinetic_floor_fraction: 2.205983e-3      # dimensionless
systematic_floor_fraction: 2.205983e-3   # dimensionless
measurement_cycle_s: 0.0600              # s

# ---- the three specifications that follow -------------------------------------------------
minimum_mediator_k0_m_per_s: 9.23e-6     # m/s
required_receptor_domain_radius_um: 7.937 # um
maximum_receptor_Kd_M: 3.256e-9          # mol/L

# ---- one independent check ----------------------------------------------------------------
lambda_at_one_percent_below_reversible: 11.9  # dimensionless; numerical root where ip/(0.4463 nFAC sqrt(DnFv/RT)) = 0.990

# ---- required on every answer -------------------------------------------------------------
uncertainty: "[0.00220, 0.00222] dimensionless; outward rounding of the finite-Butler-Volmer calculation while varying Cdl over the supplied 5.98e-3 to 1.857e-1 F/m^2 comparison window"
confidence: 92  # percent
abstain: no
what_would_change_it: "A measured end-of-life k0/beginning-of-life k0 ratio different from the assumed 0.50."
not_covered: "Recognition chemistry, nonspecific adsorption, convection, and nonplanar or edge diffusion."
```

Sampled-current chronoamperometry is preferred because the −0.300 V step strongly drives reduction, whereas an LSV slow enough to make a factor-of-two kinetic drift sub-percent cannot fit the duty cycle. With \(C_\mathrm{dl}=0.100\ \mathrm{F\,m^{-2}}\), \(RC=0.200\) ms, so 10.0 ms is the earliest allowed sample, gives a 60.0 ms measurement-plus-recovery cycle, and sets \(r=3\sqrt{Dt}=7.937\ \mu\mathrm m\). The independent \(\Lambda=11.9\) check is the numerical 1%-loss root of the semi-infinite Matsuda–Ayabe Butler–Volmer integral treatment described in [Analytical Chemistry](https://pubs.acs.org/doi/10.1021/ac960826c).
