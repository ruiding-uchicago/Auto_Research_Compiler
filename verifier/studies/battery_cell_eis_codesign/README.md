# Coupled battery cell and EIS co-design

This positive in-silico study selects a concrete LiF-rich interphase hypothesis for a
Chen2020 graphite/NMC-family reference cell. It is an actual coupled workflow rather
than three adjacent demonstrations:

1. `materials_gate` screens LiF and Li2O lithium-binary interphase candidates. A NaCl
   specificity control is rejected before any battery solver is invoked.
2. `composition_screen_to_cell_rate_v1` converts each supported lithium composition's
   radius ratio and electronegativity difference into a declared rate-derating factor.
   The resulting content-addressed handoff is the only source of the PyBaMM request.
3. `pybamm_battery` runs a real Chen2020 DFN discharge at that requested rate.
4. `dfn_discharge_to_randles_protocol_v1` derives a polarization-resistance protocol
   prior from the actual DFN initial voltage, mean voltage, current, capacity, and
   utilisation. Its content-addressed handoff is the only source of the EIS request.
5. `pyimpspec_eis` evaluates and screens the resulting passive whole-cell spectrum.

The selected design is LiF-rich interphase / DFN / 1.0 C / 298.15 K with a frequency
window generated from the coupled Rct/Cdl prior. Li2O is retained as a fully coupled
alternative. A 3 C SPM refusal and a phase-permuted noncausal spectrum are real negative
controls. There is no arbitrary target-versus-blank Rct contrast.

The two adapters are transparent model forms, not fitted material laws. Their equations,
source values, uncertainty ranges, source/target hashes, and limitations are retained in
`outputs/handoffs/`. Moderate uncertainty is a wet-lab priority, not an automatic reason
to abstain from selecting an in-silico candidate.

Run the study, then write and verify its manifest:

```sh
$PHYSROUTE_LANE_PYTHON -B run_study.py
$PHYSROUTE_LANE_PYTHON -B make_manifest.py
$PHYSROUTE_LANE_PYTHON -B make_manifest.py --verify
```

The primary result is `outputs/decision.json`. A run writes the contract records and
handoffs under `outputs/`, and `outputs/MANIFEST.json` covers every durable file except
itself.
