# Model-form adapters

The lane's typed handoffs cover semantic identity. Two cross-domain steps require a
declared physical approximation instead, so this study records each one as a separately
hashed, fully recomputable adapter.

## `binding_charge_to_moscap.v1`

Inputs are the verified blank and target `chemfet_transduction` records. With the same
base bias and device geometry for both states:

```text
Vgate_blank  = Vbase + DeltaV_binding_blank
Vgate_target = Vbase + DeltaV_binding_target
```

The adapter pins both source result hashes, all MOS geometry constants, both derived
requests, and both resulting DEVSIM records. It fails if the target shift is not larger
than blank or a request leaves the recommended voltage range.

## `device_electrostatics_to_randles.v1`

Inputs are the verified pyEQL solution record and blank/target DEVSIM records. The cell
geometry and blank exchange-current density are declared once. The requests follow:

```text
Rs         = spacing / (conductivity * area)
Rct_blank  = Vthermal / (n * j0_blank * area)
Rct_target = Rct_blank * exp(alpha * abs(psi_target - psi_blank) / Vthermal)
Q_CPE      = DEVSIM_apparent_capacitance_per_area * area
```

The exponential is a Frumkin/Butler-Volmer barrier proxy: PFOA neutralisation of a
positive guanidinium site reduces attraction of the anionic ferri/ferrocyanide reporter,
so the magnitude of the computed surface-potential displacement raises Rct. This sign
and scale require wet-lab calibration. The adapter generates blank, target, and
phase-scrambled negative-control requests from the same derived target circuit.

Every adapter JSON includes source and target paths, request/result/file hashes,
constants, equations, assumptions, derived requests, and an `adapter_sha256`. Verification
reopens all referenced records, checks their candidate contracts, recomputes the request,
and compares it exactly with the retained target record.
